;;; UV-9G Programmer — build with: guix build -f guix.scm
;;; Develop with:              guix shell -D -f guix.scm

(use-modules (guix packages)
             (guix gexp)
             (guix utils)
             (guix build-system pyproject)
             ((guix licenses) #:prefix license:)
             (gnu packages python)
             (gnu packages python-build)
             (gnu packages check))

(define %source-dir (dirname (current-filename)))

(package
  (name "uv9g-programmer")
  (version "1.0.0")
  (source (local-file %source-dir "uv9g-programmer-checkout"
                      #:recursive? #t
                      #:select? (lambda (file stat)
                                  (not (string-contains file "__pycache__")))))
  (build-system pyproject-build-system)
  (arguments
   (list
    ;; The pty test needs /dev/ptmx, which the build container may lack.
    #:test-flags #~(list "-k" "not real_tty")
    #:phases
    #~(modify-phases %standard-phases
        (add-after 'install 'install-desktop-file
          (lambda _
            (install-file "uv9g-programmer.desktop"
                          (string-append #$output "/share/applications")))))))
  (native-inputs (list python-setuptools python-wheel python-pytest python-hypothesis))
  (propagated-inputs (list `(,python "tk")))
  (home-page "https://github.com/mauriciosantoshoyos-hub/packet_wrangler")
  (synopsis "Program the Baofeng UV-9G handheld radio")
  (description
   "A Tk app that reads the Baofeng UV-9G's channels and settings over its USB
cable, edits them, backs the radio up and writes the changes back.  It saves
CHIRP-compatible image files.")
  (license license:gpl3+))
