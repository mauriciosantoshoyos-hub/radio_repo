;; Build:  guix build -f ws1040-programmer/guix.scm
;; Dev:    guix shell -D -f ws1040-programmer/guix.scm
;; Run:    guix shell -f ws1040-programmer/guix.scm -- ws1040-programmer
(use-modules (guix packages)
             (guix gexp)
             (guix git-download)
             (guix build-system pyproject)
             ((guix licenses) #:prefix license:)
             (gnu packages check)
             (gnu packages python-build)
             (gnu packages python-check)
             (gnu packages python-xyz)
             (gnu packages qt))

(define here (dirname (current-filename)))

(package
  (name "ws1040-programmer")
  (version "1.0.0")
  (source (local-file here "ws1040-programmer-checkout"
                      #:recursive? #t
                      #:select? (git-predicate here)))
  (build-system pyproject-build-system)
  (arguments
   ;; The window test needs a display; the build sandbox has none.
   (list #:test-flags #~(list "--ignore=tests/test_window.py")))
  (propagated-inputs (list python-pyside-6))
  (native-inputs (list python-setuptools python-wheel python-pytest python-hypothesis))
  (home-page "https://github.com/mauriciosantoshoyos-hub/packet_wrangler")
  (synopsis "Programmer for the Whistler WS1040 scanner")
  (description "Reads, edits and writes the memory of a Whistler WS1040 handheld
scanner (and its PSR-500 family siblings) over the USB programming cable.")
  ;; No license chosen yet by the repository owner; change when one is.
  (license license:expat))
