#!/usr/bin/env -S guile --no-auto-compile -s
!#
;;; start.scm: get the latest Total Spectrum Tutorial, build it with Guix
;;; tools, and start it on http://localhost:8087.
;;;
;;; Run it from anywhere:   ./start.scm     or     guile start.scm
;;;
;;; 1. Finds the packet_wrangler checkout: $PACKET_WRANGLER_DIR, else the
;;;    checkout this script sits in, else ~/src/packet_wrangler.
;;; 2. Clones it when missing, or pulls the latest main when present.
;;; 3. Runs total-spectrum-tutorial/run-local.sh inside
;;;    `guix shell -m manifest.scm` (Go, gcc, Node, git, rtl-sdr), which
;;;    builds the web UI and the server, starts rtl_tcp when an RTL-SDR is
;;;    plugged in, and serves the app.
;;;
;;; See spec.md, "Start script".

(use-modules (srfi srfi-1))

(define repo-url "https://github.com/mauriciosantoshoyos-hub/packet_wrangler.git")
(define app-dir "total-spectrum-tutorial")

(define (say . parts)
  "Print one progress line made of PARTS (strings)."
  (display (string-append "start.scm: " (apply string-append parts) "\n")))

(define (die . parts)
  "Print why the script stopped (PARTS are strings) and exit with status 1."
  (apply say parts)
  (exit 1))

(define (on-path? program)
  "Return the full path of PROGRAM when it is on $PATH, else #f."
  (search-path (parse-path (or (getenv "PATH") "")) program))

(define (run . args)
  "Run the command ARGS (program and its arguments); return #t when it succeeded."
  (zero? (status:exit-val (apply system* args))))

(define (git-command)
  "Return the command prefix for git, borrowing one from Guix when git isn't installed."
  (if (on-path? "git")
      '("git")
      '("guix" "shell" "git" "--" "git")))

(define (inside-checkout)
  "Return the repo root when this script sits in a packet_wrangler checkout, else #f."
  (let* ((script (canonicalize-path (car (command-line))))
         (root (dirname (dirname script))))
    (and (file-exists? (string-append root "/.git"))
         (file-exists? (string-append root "/" app-dir))
         root)))

(define (checkout-dir)
  "Return where the packet_wrangler checkout lives or should go."
  (or (getenv "PACKET_WRANGLER_DIR")
      (inside-checkout)
      (string-append (getenv "HOME") "/src/packet_wrangler")))

(define (update! dir)
  "Clone the repo into DIR, or pull the latest main into it.
A failed pull (offline, or local edits) is not fatal: the current files are used."
  (let ((git (git-command)))
    (if (file-exists? (string-append dir "/.git"))
        (begin
          (say "Getting the latest version in " dir)
          (unless (apply run (append git (list "-C" dir "pull" "--ff-only" "origin" "main")))
            (say "Could not pull (offline, or local changes); using the files already there.")))
        (begin
          (say "Downloading packet_wrangler into " dir)
          (run "mkdir" "-p" (dirname dir))
          (unless (apply run (append git (list "clone" repo-url dir)))
            (die "Could not download " repo-url ". Check the network and your GitHub access."))))))

(define (start! dir)
  "Replace this process with run-local.sh inside a Guix shell, in DIR's app folder."
  (unless (on-path? "guix")
    (die "guix is not on PATH. This script needs Guix."))
  (let ((app (string-append dir "/" app-dir)))
    (chdir app)
    (say "Building and starting Total Spectrum Tutorial (the first run downloads Go and npm packages)")
    ;; exec, so Ctrl+C reaches the server and rtl_tcp directly.
    (execlp "guix" "guix" "shell" "-m" "manifest.scm" "--" "./run-local.sh")))

(let ((dir (checkout-dir)))
  (update! dir)
  (start! dir))
