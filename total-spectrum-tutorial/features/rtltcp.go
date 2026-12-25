package features

import (
	"encoding/binary"
	"fmt"
)

// The rtl_tcp wire format (see spec.md, "rtl_tcp"). rtl_tcp, from the
// rtl-sdr package, serves a dongle on a TCP port: it first sends a 12-byte
// header, then an endless stream of 8-bit I/Q pairs. The client sends
// 5-byte commands: one command byte and a big-endian 32-bit value.

// RTL command bytes understood by rtl_tcp.
const (
	cmdFrequency  byte = 0x01
	cmdSampleRate byte = 0x02
	cmdGainMode   byte = 0x03 // 0 = automatic, 1 = manual
	cmdGain       byte = 0x04 // tenths of a dB
	cmdAGC        byte = 0x08
)

// Tuner names rtl_tcp reports in its header.
var tunerNames = map[uint32]string{1: "E4000", 2: "FC0012", 3: "FC0013", 4: "FC2580", 5: "R820T/R820T2", 6: "R828D"}

// RTLHeader is what rtl_tcp says about the dongle when a client connects.
type RTLHeader struct {
	Tuner     string
	GainSteps int
}

// ParseRTLHeader reads rtl_tcp's 12-byte greeting ("RTL0", tuner type,
// number of gain steps). It returns an error of kind "not_rtl_tcp" when
// the bytes are anything else, such as another program on that port.
func ParseRTLHeader(b []byte) (RTLHeader, error) {
	if len(b) != 12 || string(b[:4]) != "RTL0" {
		return RTLHeader{}, fmt.Errorf("not_rtl_tcp: the program on that port is not rtl_tcp")
	}
	name, ok := tunerNames[binary.BigEndian.Uint32(b[4:8])]
	if !ok {
		name = "unknown tuner"
	}
	return RTLHeader{Tuner: name, GainSteps: int(binary.BigEndian.Uint32(b[8:12]))}, nil
}

// RTLCommand encodes one rtl_tcp command: cmd is a command byte, value its
// argument (hertz, samples per second, or tenths of a dB).
func RTLCommand(cmd byte, value uint32) []byte {
	b := make([]byte, 5)
	b[0] = cmd
	binary.BigEndian.PutUint32(b[1:], value)
	return b
}

// TuneCommands returns the commands that set the dongle to settings:
// centre frequency, sample rate and gain (automatic when GainTenths < 0).
func TuneCommands(s SDRSettings) [][]byte {
	cmds := [][]byte{
		RTLCommand(cmdSampleRate, uint32(s.RateHz)),
		RTLCommand(cmdFrequency, uint32(s.CenterHz)),
	}
	if s.GainTenths < 0 {
		return append(cmds, RTLCommand(cmdGainMode, 0), RTLCommand(cmdAGC, 1))
	}
	return append(cmds, RTLCommand(cmdGainMode, 1), RTLCommand(cmdAGC, 0), RTLCommand(cmdGain, uint32(s.GainTenths)))
}
