package features

import (
	"bytes"
	"math"
	"math/cmplx"
	"math/rand/v2"
	"testing"
)

func tone(n int, cyclesPerBlock float64, amp float64) []complex128 {
	x := make([]complex128, n)
	for i := range x {
		x[i] = complex(amp, 0) * cmplx.Exp(complex(0, 2*math.Pi*cyclesPerBlock*float64(i)/FFTSize))
	}
	return x
}

func argmax(v []float64) int {
	best := 0
	for i := range v {
		if v[i] > v[best] {
			best = i
		}
	}
	return best
}

func TestFFTMatchesDFT(t *testing.T) {
	rng := rand.New(rand.NewPCG(1, 2))
	x := make([]complex128, 16)
	for i := range x {
		x[i] = complex(rng.NormFloat64(), rng.NormFloat64())
	}
	got := FFT(x)
	for k := range x {
		var want complex128
		for n := range x {
			want += x[n] * cmplx.Exp(complex(0, -2*math.Pi*float64(k*n)/16))
		}
		if cmplx.Abs(got[k]-want) > 1e-9 {
			t.Fatalf("bin %d: %v, want %v", k, got[k], want)
		}
	}
	if FFT(make([]complex128, 12)) != nil {
		t.Error("a length that is not a power of two must give nil")
	}
}

func TestPowerSpectrumPlacesTone(t *testing.T) {
	window := HannWindow(FFTSize)
	for _, cycles := range []float64{-300, -1, 0, 100, 511} {
		db := PowerSpectrum(tone(2*FFTSize, cycles, 0.5), window)
		if want := FFTSize/2 + int(cycles); argmax(db) != want {
			t.Errorf("tone at %v cycles peaked at %d, want %d", cycles, argmax(db), want)
		}
		if peak := db[argmax(db)]; math.Abs(peak-20*math.Log10(0.5)) > 0.5 {
			t.Errorf("peak %.2f dBFS, want about -6", peak)
		}
	}
	if PowerSpectrum(tone(FFTSize-1, 3, 1), window) != nil {
		t.Error("too few samples must give nil")
	}
}

func TestShrinkKeepsPeaks(t *testing.T) {
	in := []float64{1, 9, 2, 3, -5, -4}
	if got := Shrink(in, 3); !equal(got, []float64{9, 3, -4}) {
		t.Errorf("got %v", got)
	}
	if got := Shrink(in, 4); !equal(got, in) {
		t.Errorf("uneven groups must return the input, got %v", got)
	}
}

func TestSmooth(t *testing.T) {
	if got := Smooth([]float64{0, 10}, []float64{10, 0}, 0.5); !equal(got, []float64{5, 5}) {
		t.Errorf("got %v", got)
	}
	if got := Smooth(nil, []float64{1}, 0.5); !equal(got, []float64{1}) {
		t.Errorf("got %v", got)
	}
}

func TestIQFromBytes(t *testing.T) {
	got := IQFromBytes([]byte{255, 0, 127, 128, 9})
	if len(got) != 2 || real(got[0]) != 1 || imag(got[0]) != -1 || math.Abs(real(got[1])) > 0.01 {
		t.Errorf("got %v", got)
	}
}

func TestRTLHeaderAndCommands(t *testing.T) {
	h, err := ParseRTLHeader([]byte{'R', 'T', 'L', '0', 0, 0, 0, 5, 0, 0, 0, 29})
	if err != nil || h.Tuner != "R820T/R820T2" || h.GainSteps != 29 {
		t.Errorf("got %+v, %v", h, err)
	}
	if _, err := ParseRTLHeader([]byte("HTTP/1.1 200")); err == nil {
		t.Error("another program must be refused")
	}
	if got := RTLCommand(cmdFrequency, 162_550_000); !bytes.Equal(got, []byte{1, 0x09, 0xb0, 0x50, 0xf0}) {
		t.Errorf("frequency command %x", got)
	}
	auto := TuneCommands(SDRSettings{Source: SourceRTL, CenterHz: 1e8, RateHz: 2_048_000, GainTenths: -1})
	manual := TuneCommands(SDRSettings{Source: SourceRTL, CenterHz: 1e8, RateHz: 2_048_000, GainTenths: 297})
	if len(auto) != 4 || auto[2][0] != cmdGainMode || auto[2][4] != 0 {
		t.Errorf("auto gain commands %x", auto)
	}
	if last := manual[len(manual)-1]; last[0] != cmdGain || last[4] != 41 || last[3] != 1 { // 297 = 0x0129
		t.Errorf("manual gain command %x", last)
	}
}

func TestCheckSDRSettings(t *testing.T) {
	good := SDRSettings{Source: SourceDemo, CenterHz: 162_475_000, RateHz: 2_048_000, GainTenths: -1}
	if p := CheckSDRSettings(good); p != nil {
		t.Fatal(p)
	}
	bad := []SDRSettings{
		{Source: "hackrf", CenterHz: good.CenterHz, RateHz: good.RateHz},
		{Source: SourceRTL, CenterHz: 10_000_000, RateHz: good.RateHz},
		{Source: SourceRTL, CenterHz: 2_400_000_000, RateHz: good.RateHz},
		{Source: SourceRTL, CenterHz: good.CenterHz, RateHz: 3_200_000},
		{Source: SourceRTL, CenterHz: good.CenterHz, RateHz: good.RateHz, GainTenths: 501},
		{Source: SourceRTL, CenterHz: good.CenterHz, RateHz: good.RateHz, GainTenths: -2},
	}
	for _, s := range bad {
		if p := CheckSDRSettings(s); p == nil || p.Kind != "bad_sdr" {
			t.Errorf("%+v accepted", s)
		}
	}
}

// TestDemoShowsWeatherRadio tunes the demo to the NOAA channels and checks
// that WX1 at 162.550 MHz stands well above the noise where it should.
func TestDemoShowsWeatherRadio(t *testing.T) {
	s := SDRSettings{Source: SourceDemo, CenterHz: 162_475_000, RateHz: 1_024_000, GainTenths: -1}
	iq := DemoIQ(s, 0, 4*FFTSize, false, rand.New(rand.NewPCG(7, 7)))
	db := PowerSpectrum(iq, HannWindow(FFTSize))
	binHz := float64(s.RateHz) / FFTSize
	wx1 := FFTSize/2 + int(math.Round(75_000/binHz))
	peak := db[wx1-3 : wx1+4][argmax(db[wx1-3:wx1+4])]
	quiet := db[FFTSize/2-int(math.Round(300_000/binHz))]
	if peak-quiet < 20 {
		t.Errorf("WX1 at %.1f dB is not clear of the noise at %.1f dB", peak, quiet)
	}
}

func TestDemoKeyUp(t *testing.T) {
	s := SDRSettings{Source: SourceDemo, CenterHz: 462_562_500, RateHz: 1_024_000, GainTenths: -1}
	window := HannWindow(FFTSize)
	off := PowerSpectrum(DemoIQ(s, 0, 2*FFTSize, false, rand.New(rand.NewPCG(1, 1))), window)
	on := PowerSpectrum(DemoIQ(s, 0, 2*FFTSize, true, rand.New(rand.NewPCG(1, 1))), window)
	if on[FFTSize/2]-off[FFTSize/2] < 30 {
		t.Errorf("the simulated key-up should stand out: %.1f vs %.1f", on[FFTSize/2], off[FFTSize/2])
	}
}

func TestSDRAddress(t *testing.T) {
	none := func(string) string { return "" }
	set := func(string) string { return "10.0.0.5:1234" }
	if sdrAddress(none) != "127.0.0.1:1234" || sdrAddress(set) != "10.0.0.5:1234" {
		t.Error("SDR_ADDR handling")
	}
}

func equal(a, b []float64) bool {
	if len(a) != len(b) {
		return false
	}
	for i := range a {
		if math.Abs(a[i]-b[i]) > 1e-9 {
			return false
		}
	}
	return true
}
