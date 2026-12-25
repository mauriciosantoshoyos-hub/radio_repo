;;; The tools Total Spectrum Tutorial needs to build and run on Guix:
;;;   guix shell -m manifest.scm
;;; start.scm uses it. Go 1.25 or later and Node 22 or later are needed;
;;; without version numbers Guix picks its newest. rtl-sdr provides rtl_tcp
;;; for the Spectrum Lab (see spec.md, "Spectrum Lab").
(specifications->manifest
 '("go" "gcc-toolchain" "node" "git" "coreutils" "bash" "nss-certs"
   "curl" "rtl-sdr"))
