;;; Aerial — build with: guix build -f guix.scm
;;; Develop with:         guix shell -D -f guix.scm
;;; Install with:         guix package -f guix.scm

(use-modules (guix packages)
             (guix gexp)
             (guix utils)
             (guix build-system)
             (guix build-system cmake)
             ((guix licenses) #:prefix license:)
             (gnu packages commencement)
             (gnu packages cpp)
             (gnu packages gl)
             (gnu packages pkg-config)
             (gnu packages pulseaudio)
             (gnu packages radio))

(define %source-dir (dirname (current-filename)))

(define aerial
  (package
    (name "aerial")
    (version "1.0.0")
    (source (local-file %source-dir "aerial-checkout"
                        #:recursive? #t
                        #:select? (lambda (file stat)
                                    (not (or (string-contains file "/build")
                                             (string-contains file "/.cache"))))))
    (build-system cmake-build-system)
    (arguments
     (list
      ;; Warnings stay errors in development; a newer compiler's new warnings
      ;; shouldn't break a user's install.
      #:configure-flags #~(list "-DAERIAL_WERROR=OFF")))
    (native-inputs (list pkg-config))
    (inputs (list glfw nlohmann-json pulseaudio rtl-sdr))
    (home-page "https://github.com/mauriciosantoshoyos-hub/packet_wrangler")
    (synopsis "Receiver for RTL-SDR dongles with spectrum, waterfall and RDS")
    (description
     "Aerial is a desktop receiver for RTL-SDR USB dongles.  It shows a live
spectrum and waterfall, tunes by clicking, and plays WFM (with stereo and RDS),
NFM, AM, USB, LSB and CW.  It has squelch, bookmarks, a scanner, IQ and audio
recording, and a built-in simulated device for use without hardware.")
    (license license:gpl3+)))

;; Aerial is C++23 (std::expected), so build it with GCC 14 whatever the
;; channel's default compiler is.
(package-with-c-toolchain aerial `(("toolchain" ,gcc-toolchain-14)))
