package features

import (
	"math"
	"math/cmplx"
)

// Pure signal processing for the Spectrum Lab (see spec.md, "Spectrum Lab").
// Every function takes its samples as parameters and returns new slices.

// FFTSize is the number of samples in one transform.
const FFTSize = 1024

// DisplayBins is how many power values one frame sends to the page.
const DisplayBins = 512

// FloorDB is the lowest value a frame reports, so silence and log(0) stay finite.
const FloorDB = -120.0

// IQFromBytes turns rtl_tcp's interleaved unsigned 8-bit I/Q bytes into
// complex samples scaled to about -1..+1.
//
// raw is I0, Q0, I1, Q1…; an odd last byte is ignored. 127.5 is the
// zero level of the dongle's 8-bit converter.
func IQFromBytes(raw []byte) []complex128 {
	out := make([]complex128, len(raw)/2)
	for i := range out {
		re := (float64(raw[2*i]) - 127.5) / 127.5
		im := (float64(raw[2*i+1]) - 127.5) / 127.5
		out[i] = complex(re, im)
	}
	return out
}

// HannWindow returns the Hann window of length n, which tapers each block
// so a strong signal does not smear across the whole display.
func HannWindow(n int) []float64 {
	w := make([]float64, n)
	for i := range w {
		w[i] = 0.5 - 0.5*math.Cos(2*math.Pi*float64(i)/float64(n-1))
	}
	return w
}

// FFT returns the discrete Fourier transform of x, whose length must be a
// power of two (it returns nil otherwise).
func FFT(x []complex128) []complex128 {
	n := len(x)
	if n == 0 || n&(n-1) != 0 {
		return nil
	}
	// Performance exception: an in-place iterative radix-2 transform on a
	// private copy; nothing outside this function sees the buffer change.
	a := make([]complex128, n)
	bits := 0
	for 1<<bits < n {
		bits++
	}
	for i := range x {
		a[reverseBits(i, bits)] = x[i]
	}
	for size := 2; size <= n; size *= 2 {
		step := cmplx.Exp(complex(0, -2*math.Pi/float64(size)))
		for start := 0; start < n; start += size {
			w := complex(1, 0)
			for k := 0; k < size/2; k++ {
				u, v := a[start+k], w*a[start+k+size/2]
				a[start+k], a[start+k+size/2] = u+v, u-v
				w *= step
			}
		}
	}
	return a
}

func reverseBits(i, bits int) int {
	r := 0
	for b := 0; b < bits; b++ {
		r = r<<1 | (i>>b)&1
	}
	return r
}

// PowerSpectrum returns the average power, in dB relative to full scale, of
// every FFTSize block in iq, ordered from the lowest frequency to the
// highest (the centre frequency sits in the middle).
//
// window tapers each block and must have FFTSize values. Fewer than
// FFTSize samples give nil.
func PowerSpectrum(iq []complex128, window []float64) []float64 {
	blocks := len(iq) / FFTSize
	if blocks == 0 || len(window) != FFTSize {
		return nil
	}
	gain := 0.0
	for _, v := range window {
		gain += v
	}
	sum := make([]float64, FFTSize)
	for b := 0; b < blocks; b++ {
		block := make([]complex128, FFTSize)
		for i := range block {
			block[i] = iq[b*FFTSize+i] * complex(window[i], 0)
		}
		for i, v := range FFT(block) {
			m := cmplx.Abs(v) / gain
			sum[(i+FFTSize/2)%FFTSize] += m * m
		}
	}
	out := make([]float64, FFTSize)
	for i, p := range sum {
		out[i] = math.Max(FloorDB, 10*math.Log10(p/float64(blocks)+1e-30))
	}
	return out
}

// Shrink reduces power values to n display bins by keeping the strongest
// value in each group, so a narrow signal never disappears between pixels.
// len(db) must be a multiple of n; otherwise db is returned unchanged.
func Shrink(db []float64, n int) []float64 {
	if n <= 0 || len(db)%n != 0 {
		return append([]float64(nil), db...)
	}
	group := len(db) / n
	out := make([]float64, n)
	for i := range out {
		best := db[i*group]
		for _, v := range db[i*group : (i+1)*group] {
			best = math.Max(best, v)
		}
		out[i] = best
	}
	return out
}

// Smooth blends a new spectrum into the previous one so the display does
// not flicker. alpha is the share of the new frame (0..1); a previous
// spectrum of another length is ignored.
func Smooth(prev, next []float64, alpha float64) []float64 {
	if len(prev) != len(next) {
		return append([]float64(nil), next...)
	}
	out := make([]float64, len(next))
	for i := range next {
		out[i] = alpha*next[i] + (1-alpha)*prev[i]
	}
	return out
}

// TenthsDB rounds dB values to whole tenths for a compact JSON frame.
func TenthsDB(db []float64) []int {
	out := make([]int, len(db))
	for i, v := range db {
		out[i] = int(math.Round(v * 10))
	}
	return out
}
