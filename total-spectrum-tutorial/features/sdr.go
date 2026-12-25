package features

import (
	"context"
	"io"
	"math/rand/v2"
	"net"
	"net/http"
	"os"
	"strconv"
	"sync"
	"time"

	"app/internal/core"
)

// The Spectrum Lab shell (see spec.md, "Spectrum Lab"): one sampler at a
// time reads the demo band or a dongle through rtl_tcp, and the page polls
// for the newest frame. Everything it computes comes from dsp.go.

// framePeriod is how often a new frame is made; idleStop is how long the
// sampler runs without anyone asking for frames, so the dongle is let go.
const (
	framePeriod = 100 * time.Millisecond
	idleStop    = 30 * time.Second
	keyUpLength = 4 * time.Second
)

// SDRFrame is one spectrum line for the page.
type SDRFrame struct {
	Seq      int64       `json:"seq"`
	Settings SDRSettings `json:"settings"`
	Bins     []int       `json:"bins"` // tenths of dBFS, lowest frequency first
	Tuner    string      `json:"tuner"`
}

type sdrStatus struct {
	Running  bool        `json:"running"`
	Settings SDRSettings `json:"settings"`
	Error    string      `json:"error"`
	Address  string      `json:"rtl_tcp"`
	Rates    []int       `json:"rates"`
	Frame    *SDRFrame   `json:"frame,omitempty"`
}

// sdrHub owns the one running sampler. It is the stateful shell: a mutex,
// the current settings and the newest frame.
type sdrHub struct {
	addr string // rtl_tcp address, from SDR_ADDR

	mu       sync.Mutex
	cancel   context.CancelFunc
	retune   chan SDRSettings
	settings SDRSettings
	frame    *SDRFrame
	seq      int64
	err      string
	polled   time.Time
	keyUntil time.Time
}

// sdrAddress returns where rtl_tcp listens: SDR_ADDR, else rtl_tcp's own
// default of 127.0.0.1:1234. It comes from the environment only, never from
// a request, so the server cannot be pointed at other hosts.
func sdrAddress(env func(string) string) string {
	if a := env("SDR_ADDR"); a != "" {
		return a
	}
	return "127.0.0.1:1234"
}

func sdrRoutes() []core.Route {
	h := &sdrHub{addr: sdrAddress(os.Getenv)}
	return []core.Route{
		{Method: "GET", Path: "/api/sdr", Access: core.User, Handler: h.status},
		{Method: "GET", Path: "/api/sdr/frame", Access: core.User, Handler: h.nextFrame},
		{Method: "POST", Path: "/api/sdr/start", Access: core.User, Handler: h.start},
		{Method: "POST", Path: "/api/sdr/stop", Access: core.User, Handler: h.stop},
		{Method: "POST", Path: "/api/sdr/keyup", Access: core.User, Handler: h.keyUp},
	}
}

func (h *sdrHub) snapshot(withFrame bool) sdrStatus {
	h.mu.Lock()
	defer h.mu.Unlock()
	st := sdrStatus{Running: h.cancel != nil, Settings: h.settings, Error: h.err, Address: h.addr, Rates: SampleRates}
	if withFrame {
		st.Frame = h.frame
	}
	return st
}

func (h *sdrHub) status(a *core.App, w http.ResponseWriter, r *http.Request) error {
	return core.JSON(w, h.snapshot(false))
}

// nextFrame answers with the newest frame when it is newer than ?after=,
// and otherwise with the status alone, so the page can poll cheaply.
func (h *sdrHub) nextFrame(a *core.App, w http.ResponseWriter, r *http.Request) error {
	after, _ := strconv.ParseInt(r.URL.Query().Get("after"), 10, 64) // a bad value means "any frame"
	h.mu.Lock()
	h.polled = time.Now()
	fresh := h.frame != nil && h.frame.Seq > after
	h.mu.Unlock()
	return core.JSON(w, h.snapshot(fresh))
}

// start tunes the sampler, starting it if needed. Retuning the same source
// keeps the connection to the dongle open.
func (h *sdrHub) start(a *core.App, w http.ResponseWriter, r *http.Request) error {
	var in SDRSettings
	if err := core.Decode(w, r, &in); err != nil {
		return err
	}
	if p := CheckSDRSettings(in); p != nil {
		return fail(p)
	}
	h.mu.Lock()
	if h.cancel != nil && h.settings.Source == in.Source {
		h.settings = in
		select {
		case h.retune <- in:
		default: // a retune is already waiting; the loop reads h.settings anyway
		}
		h.mu.Unlock()
		return core.JSON(w, h.snapshot(false))
	}
	if h.cancel != nil {
		h.cancel()
	}
	ctx, cancel := context.WithCancel(context.Background())
	h.cancel, h.retune, h.settings, h.err, h.frame, h.polled = cancel, make(chan SDRSettings, 1), in, "", nil, time.Now()
	retune := h.retune
	h.mu.Unlock()
	go h.run(ctx, in, retune)
	return core.JSON(w, h.snapshot(false))
}

func (h *sdrHub) stop(a *core.App, w http.ResponseWriter, r *http.Request) error {
	h.mu.Lock()
	if h.cancel != nil {
		h.cancel()
		h.cancel = nil
	}
	h.mu.Unlock()
	return core.JSON(w, h.snapshot(false))
}

// keyUp makes the demo band show "your" GMRS signal for a few seconds, as if
// the UV-9G had been keyed. It does nothing to a real dongle.
func (h *sdrHub) keyUp(a *core.App, w http.ResponseWriter, r *http.Request) error {
	h.mu.Lock()
	h.keyUntil = time.Now().Add(keyUpLength)
	h.mu.Unlock()
	return core.JSON(w, map[string]bool{"ok": true})
}

// finish records why the sampler ended, unless a newer one replaced it.
func (h *sdrHub) finish(ctx context.Context, reason string) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if ctx.Err() == nil && h.cancel != nil {
		h.cancel()
		h.cancel = nil
		h.err = reason
	}
}

// publish stores a new frame unless the sampler was replaced, and reports
// whether the sampler should keep going (it stops when nobody watches).
func (h *sdrHub) publish(ctx context.Context, bins []float64, tuner string) (SDRSettings, bool, bool) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if ctx.Err() != nil {
		return SDRSettings{}, false, false
	}
	h.seq++
	h.frame = &SDRFrame{Seq: h.seq, Settings: h.settings, Bins: TenthsDB(bins), Tuner: tuner}
	return h.settings, time.Now().Before(h.keyUntil), time.Since(h.polled) < idleStop
}

func (h *sdrHub) run(ctx context.Context, s SDRSettings, retune chan SDRSettings) {
	if s.Source == SourceDemo {
		h.runDemo(ctx, s)
		return
	}
	h.runRTL(ctx, s, retune)
}

func (h *sdrHub) runDemo(ctx context.Context, s SDRSettings) {
	rng := rand.New(rand.NewPCG(uint64(time.Now().UnixNano()), 1))
	window := HannWindow(FFTSize)
	start := time.Now()
	tick := time.NewTicker(framePeriod)
	defer tick.Stop()
	var shown []float64
	keyed := false
	for {
		iq := DemoIQ(s, time.Since(start).Seconds(), 4*FFTSize, keyed, rng)
		shown = Smooth(shown, Shrink(PowerSpectrum(iq, window), DisplayBins), 0.5)
		next, k, watched := h.publish(ctx, shown, "demo")
		if !watched {
			h.finish(ctx, "Stopped because nobody was watching")
			return
		}
		s, keyed = next, k
		select {
		case <-ctx.Done():
			return
		case <-tick.C:
		}
	}
}

// runRTL connects to rtl_tcp and turns its stream into frames until ctx
// ends, the connection drops, or nobody watches.
func (h *sdrHub) runRTL(ctx context.Context, s SDRSettings, retune chan SDRSettings) {
	conn, err := (&net.Dialer{Timeout: 3 * time.Second}).DialContext(ctx, "tcp", h.addr)
	if err != nil {
		h.finish(ctx, "Could not reach rtl_tcp at "+h.addr+". Is the dongle plugged in and rtl_tcp running?")
		return
	}
	go func() { <-ctx.Done(); conn.Close() }()
	head := make([]byte, 12)
	if _, err := io.ReadFull(conn, head); err != nil {
		h.finish(ctx, "rtl_tcp closed the connection before saying hello")
		return
	}
	info, err := ParseRTLHeader(head)
	if err != nil {
		h.finish(ctx, "The program at "+h.addr+" is not rtl_tcp")
		return
	}
	if !sendAll(conn, TuneCommands(s)) {
		h.finish(ctx, "Could not tune the dongle")
		return
	}
	h.readRTL(ctx, conn, info.Tuner, retune)
}

func sendAll(conn net.Conn, cmds [][]byte) bool {
	for _, c := range cmds {
		if _, err := conn.Write(c); err != nil {
			return false
		}
	}
	return true
}

// readRTL drains the sample stream, which never pauses, and makes one frame
// per framePeriod from the newest samples.
func (h *sdrHub) readRTL(ctx context.Context, conn net.Conn, tuner string, retune chan SDRSettings) {
	window := HannWindow(FFTSize)
	buf := make([]byte, 8*FFTSize) // 4 transforms' worth of I/Q pairs
	var shown []float64
	last := time.Time{}
	for {
		if _, err := io.ReadFull(conn, buf); err != nil {
			h.finish(ctx, "The dongle stopped sending samples (unplugged, or rtl_tcp stopped)")
			return
		}
		select {
		case s := <-retune:
			if !sendAll(conn, TuneCommands(s)) {
				h.finish(ctx, "Could not tune the dongle")
				return
			}
			shown = nil
		default:
		}
		if time.Since(last) < framePeriod {
			continue
		}
		last = time.Now()
		shown = Smooth(shown, Shrink(PowerSpectrum(IQFromBytes(buf), window), DisplayBins), 0.5)
		if _, _, watched := h.publish(ctx, shown, tuner); !watched {
			h.finish(ctx, "Stopped because nobody was watching")
			return
		}
	}
}
