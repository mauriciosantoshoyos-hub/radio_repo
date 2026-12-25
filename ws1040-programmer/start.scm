#!/usr/bin/env -S guile --no-auto-compile -s
!#
;;; start.scm: get the latest WS1040 Programmer, build it with Guix, start it.
;;;
;;; Run it from anywhere:   ./start.scm [file-to-open]   or   guile start.scm
;;;
;;; 1. Finds the radio_repo checkout: $RADIO_REPO_DIR, else the
;;;    checkout this script sits in, else ~/src/radio_repo.
;;; 2. Clones it when missing, or pulls the latest main when present.
;;; 3. Builds the app with `guix build -f ws1040-programmer/guix.scm`
;;;    (Guix only rebuilds when the code changed, and runs the tests).
;;; 4. Starts the built app, passing on any arguments.
;;;
;;; See docs/spec.md, "Start script".

(use-modules (ice-9 popen)
             (ice-9 rdelim)
             (srfi srfi-1))

(define repo-url "https://github.com/mauriciosantoshoyos-hub/radio_repo.git")
(define app-dir "ws1040-programmer")
(define app-bin "ws1040-programmer")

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
  "Return the repo root when this script sits in a radio_repo checkout, else #f."
  (let* ((script (canonicalize-path (car (command-line))))
         (root (dirname (dirname script))))
    (and (file-exists? (string-append root "/.git"))
         (file-exists? (string-append root "/" app-dir))
         root)))

(define (checkout-dir)
  "Return where the radio_repo checkout lives or should go."
  (or (getenv "RADIO_REPO_DIR")
      (inside-checkout)
      (string-append (getenv "HOME") "/src/radio_repo")))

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
          (say "Downloading radio_repo into " dir)
          (run "mkdir" "-p" (dirname dir))
          (unless (apply run (append git (list "clone" repo-url dir)))
            (die "Could not download " repo-url ". Check the network and your GitHub access."))))))

(define (read-lines port)
  "Return every line left on PORT, in order."
  (let loop ((acc '()))
    (let ((line (read-line port)))
      (if (eof-object? line) (reverse acc) (loop (cons line acc))))))

(define (build dir)
  "Build the app from DIR with Guix and return its store path.
Build messages go to the terminal; only the store path is read."
  (unless (on-path? "guix")
    (die "guix is not on PATH. This script needs Guix."))
  (say "Building with Guix (the first time takes a while; later runs are quick)")
  (let* ((port (open-pipe* OPEN_READ "guix" "build" "-f"
                           (string-append dir "/" app-dir "/guix.scm")))
         (lines (filter (lambda (l) (string-prefix? "/gnu/store/" l)) (read-lines port)))
         (status (close-pipe port)))
    (if (and (zero? (status:exit-val status)) (pair? lines))
        (last lines)
        (die "The build failed; the messages above say why."))))

(define (start! store args)
  "Replace this process with the app built at STORE, passing ARGS on."
  (let ((bin (string-append store "/bin/" app-bin)))
    (unless (file-exists? bin)
      (die "The build finished but " bin " is missing."))
    (say "Starting WS1040 Programmer")
    (apply execl bin bin args)))

(let ((dir (checkout-dir)))
  (update! dir)
  ;; Exports and saves default to the checkout's ignored ws1040-programmer/exports folder.
  (setenv "WS1040_EXPORT_DIR" (string-append dir "/" app-dir "/exports"))
  (start! (build dir) (cdr (command-line))))
