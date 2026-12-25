package features

import (
	"math"
	"math/rand/v2"
)

// SDRSource says where Spectrum Lab samples come from.
type SDRSource string

const (
	// SourceDemo is the built-in simulated band, which needs no hardware.
	SourceDemo SDRSource = "demo"
	// SourceRTL is a real RTL-SDR dongle served by rtl_tcp.
	SourceRTL SDRSource = "rtl"
)

// RTL-SDR tuning limits: the R820T/R828D tuners in common dongles tune
// about 24 to 1766 MHz.
const (
	MinCenterHz = 24_000_000
	MaxCenterHz = 1_766_000_000
)

// SampleRates are the rates offered; each is also the width of spectrum
// shown. Rates above 2.4 MS/s drop samples on many dongles.
var SampleRates = []int{1_024_000, 1_400_000, 1_800_000, 2_048_000, 2_400_000}

// SDRSettings is one Spectrum Lab tuning.
type SDRSettings struct {
	Source     SDRSource `json:"source"`
	CenterHz   int64     `json:"center_hz"`
	RateHz     int       `json:"rate_hz"`
	GainTenths int       `json:"gain_tenths"` // -1 = automatic
}

// CheckSDRSettings validates a tuning request. It returns a Problem of kind
// "bad_sdr" naming the first thing wrong: the source, the centre frequency,
// the sample rate, or a gain outside -1 (automatic) to 500 (50.0 dB).
func CheckSDRSettings(s SDRSettings) *Problem {
	switch {
	case s.Source != SourceDemo && s.Source != SourceRTL:
		return &Problem{"bad_sdr", "Choose the demo or your RTL-SDR"}
	case s.CenterHz < MinCenterHz || s.CenterHz > MaxCenterHz:
		return &Problem{"bad_sdr", "An RTL-SDR tunes 24 to 1766 MHz"}
	case !validRate(s.RateHz):
		return &Problem{"bad_sdr", "Choose one of the offered sample rates"}
	case s.GainTenths < -1 || s.GainTenths > 500:
		return &Problem{"bad_sdr", "Gain must be automatic or 0 to 50 dB"}
	}
	return nil
}

func validRate(rate int) bool {
	for _, r := range SampleRates {
		if r == rate {
			return true
		}
	}
	return false
}

// StationKind is how a simulated station is modulated in the demo band.
type StationKind string

const (
	KindFMVoice     StationKind = "fm-voice"     // narrow FM, steady (weather radio)
	KindFMBroadcast StationKind = "fm-broadcast" // wide FM broadcast
	KindAM          StationKind = "am"           // AM carrier with sidebands (aircraft)
	KindBurst       StationKind = "burst"        // a two-way user who keys up now and then
	KindControl     StationKind = "control"      // a trunked system's always-on control channel
	KindPulses      StationKind = "pulses"       // short wide data bursts (ADS-B)
	KindYou         StationKind = "you"          // the demo's "simulate my key-up" signal
)

// DemoStation is one simulated signal in the demo band. LevelDB is its
// strength relative to full scale.
type DemoStation struct {
	Name    string
	FreqHz  int64
	Kind    StationKind
	LevelDB float64
}

// DemoStations is the simulated band. The names say "simulated": they are
// typical of the services found on those frequencies, not real stations.
var DemoStations = []DemoStation{
	{"Simulated FM broadcast", 89_100_000, KindFMBroadcast, -20},
	{"Simulated FM broadcast", 93_500_000, KindFMBroadcast, -28},
	{"Simulated FM broadcast", 97_900_000, KindFMBroadcast, -18},
	{"Simulated FM broadcast", 101_300_000, KindFMBroadcast, -25},
	{"Simulated FM broadcast", 105_500_000, KindFMBroadcast, -22},
	{"Simulated aircraft (AM)", 124_350_000, KindAM, -45},
	{"Simulated ISS voice downlink", 145_800_000, KindBurst, -60},
	{"Simulated NOAA WX1", 162_550_000, KindFMVoice, -42},
	{"Simulated NOAA WX2", 162_400_000, KindFMVoice, -55},
	{"Simulated NOAA WX3", 162_475_000, KindFMVoice, -62},
	{"Simulated GMRS user on channel 3", 462_612_500, KindBurst, -50},
	{"Simulated GMRS repeater output", 462_675_000, KindBurst, -40},
	{"Your simulated key-up, GMRS channel 1", 462_562_500, KindYou, -15},
	{"Simulated P25 control channel", 851_212_500, KindControl, -38},
	{"Simulated ADS-B", 1_090_000_000, KindPulses, -30},
}

// burstOn says whether a two-way user is talking at time t (seconds).
// Each station gets its own rhythm from its frequency, so they don't key
// up together.
func burstOn(freq int64, t float64) bool {
	period := 6 + float64(freq%5)
	phase := math.Mod(t+float64(freq%7), period)
	return phase < period*0.4
}

// DemoIQ returns n complex samples of the simulated band around settings'
// centre frequency, starting at time t (seconds).
//
// keyed says whether the person pressed "Simulate my key-up"; rng supplies
// the receiver noise and the random parts of each signal, so tests can
// pass a seeded generator.
func DemoIQ(s SDRSettings, t float64, n int, keyed bool, rng *rand.Rand) []complex128 {
	out := make([]complex128, n)
	noise := math.Pow(10, -75.0/20) // a quiet receiver: noise near -75 dBFS per bin
	for i := range out {
		out[i] = complex(rng.NormFloat64()*noise, rng.NormFloat64()*noise)
	}
	half := float64(s.RateHz) / 2
	for _, st := range DemoStations {
		offset := float64(st.FreqHz - s.CenterHz)
		if math.Abs(offset) > half || !stationActive(st, t, keyed) {
			continue
		}
		out = addStation(out, st, offset, float64(s.RateHz), t, rng)
	}
	return out
}

func stationActive(st DemoStation, t float64, keyed bool) bool {
	switch st.Kind {
	case KindYou:
		return keyed
	case KindBurst:
		return burstOn(st.FreqHz, t)
	}
	return true
}

// addStation returns iq with one station's signal added at offset hertz
// from the centre. rate is the sample rate.
func addStation(iq []complex128, st DemoStation, offset, rate, t float64, rng *rand.Rand) []complex128 {
	out := append([]complex128(nil), iq...)
	amp := math.Pow(10, st.LevelDB/20)
	phase := rng.Float64() * 2 * math.Pi
	// Peak frequency swing of the modulation, and how fast it changes.
	dev, tone := 0.0, 0.0
	switch st.Kind {
	case KindFMBroadcast:
		dev, tone = 60_000, 1_100
	case KindFMVoice, KindBurst, KindYou:
		dev, tone = 2_500, 700
	case KindControl:
		dev, tone = 1_800, 2_400
	}
	for i := range out {
		ts := float64(i) / rate
		switch st.Kind {
		case KindAM:
			envelope := 1 + 0.6*math.Sin(2*math.Pi*900*ts)
			phase += 2 * math.Pi * offset / rate
			out[i] += complex(amp*envelope*math.Cos(phase), amp*envelope*math.Sin(phase))
		case KindPulses:
			if math.Mod(t*1000+ts*1e6, 400) < 120 { // 120 µs bursts
				out[i] += complex(amp*rng.NormFloat64(), amp*rng.NormFloat64())
			}
		default:
			inst := offset + dev*math.Sin(2*math.Pi*tone*(t+ts))
			phase += 2 * math.Pi * inst / rate
			out[i] += complex(amp*math.Cos(phase), amp*math.Sin(phase))
		}
	}
	return out
}
