package features_test

import (
	"io"
	"math"
	"net"
	"testing"
	"time"

	"app/features"
	"app/internal/coretest"
	"app/migrations"
)

// waitFrame polls until a frame arrives or the status reports an error.
func waitFrame(t *testing.T, c *coretest.Client) map[string]any {
	t.Helper()
	for range 50 {
		st := c.Do("GET", "/api/sdr/frame?after=0", nil, 200)
		if f, ok := st["frame"].(map[string]any); ok {
			return f
		}
		if st["error"] != "" {
			t.Fatalf("sampler stopped: %v", st["error"])
		}
		time.Sleep(50 * time.Millisecond)
	}
	t.Fatal("no frame arrived")
	return nil
}

func TestSpectrumLabDemo(t *testing.T) {
	s := coretest.New(t, migrations.FS, features.Routes())
	ann := s.SignUp("ann", false)
	ann.Do("POST", "/api/sdr/start", map[string]any{"source": "demo", "center_hz": 5, "rate_hz": 2048000, "gain_tenths": -1}, 400)
	ann.Do("POST", "/api/sdr/start", map[string]any{"source": "demo", "center_hz": 162475000, "rate_hz": 2048000, "gain_tenths": -1}, 200)
	f := waitFrame(t, ann)
	if bins := f["bins"].([]any); len(bins) != features.DisplayBins {
		t.Fatalf("got %d bins", len(bins))
	}
	ann.Do("POST", "/api/sdr/keyup", nil, 200)
	ann.Do("POST", "/api/sdr/stop", nil, 200)
	if ann.Do("GET", "/api/sdr", nil, 200)["running"] != false {
		t.Fatal("stop did not stop")
	}
}

// fakeRTLTCP serves rtl_tcp's greeting and a steady tone, and records the
// commands it receives.
func fakeRTLTCP(t *testing.T) (string, chan []byte) {
	t.Helper()
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { ln.Close() })
	cmds := make(chan []byte, 32)
	go func() {
		conn, err := ln.Accept()
		if err != nil {
			return
		}
		defer conn.Close()
		conn.Write([]byte{'R', 'T', 'L', '0', 0, 0, 0, 5, 0, 0, 0, 29})
		go func() {
			for {
				c := make([]byte, 5)
				if _, err := io.ReadFull(conn, c); err != nil {
					return
				}
				cmds <- c
			}
		}()
		block := make([]byte, 2*1024)
		for i := 0; i < 1024; i++ { // a tone 64 bins above centre
			ph := 2 * math.Pi * 64 * float64(i) / 1024
			block[2*i] = byte(127.5 + 100*math.Cos(ph))
			block[2*i+1] = byte(127.5 + 100*math.Sin(ph))
		}
		for {
			if _, err := conn.Write(block); err != nil {
				return
			}
			time.Sleep(time.Millisecond)
		}
	}()
	return ln.Addr().String(), cmds
}

func TestSpectrumLabRTLTCP(t *testing.T) {
	addr, cmds := fakeRTLTCP(t)
	t.Setenv("SDR_ADDR", addr)
	s := coretest.New(t, migrations.FS, features.Routes())
	ann := s.SignUp("ann", false)
	ann.Do("POST", "/api/sdr/start", map[string]any{"source": "rtl", "center_hz": 462600000, "rate_hz": 2048000, "gain_tenths": 297}, 200)
	f := waitFrame(t, ann)
	if f["tuner"] != "R820T/R820T2" {
		t.Errorf("tuner %v", f["tuner"])
	}
	bins := f["bins"].([]any)
	best := 0
	for i := range bins {
		if bins[i].(float64) > bins[best].(float64) {
			best = i
		}
	}
	if best != features.DisplayBins/2+32 { // 64 FFT bins = 32 display bins
		t.Errorf("tone shown at bin %d", best)
	}
	first := <-cmds
	if first[0] != 0x02 {
		t.Errorf("the sample rate should be set first, got %x", first)
	}
	ann.Do("POST", "/api/sdr/stop", nil, 200)
}

func TestSpectrumLabNoDongle(t *testing.T) {
	t.Setenv("SDR_ADDR", "127.0.0.1:1") // nothing listens there
	s := coretest.New(t, migrations.FS, features.Routes())
	ann := s.SignUp("ann", false)
	ann.Do("POST", "/api/sdr/start", map[string]any{"source": "rtl", "center_hz": 162475000, "rate_hz": 2048000, "gain_tenths": -1}, 200)
	for range 100 {
		st := ann.Do("GET", "/api/sdr", nil, 200)
		if st["error"] != "" {
			if st["running"] != false {
				t.Fatal("an error must stop the sampler")
			}
			return
		}
		time.Sleep(50 * time.Millisecond)
	}
	t.Fatal("no error reported")
}
