#!/usr/bin/env -S guile --no-auto-compile -s
!#
;;; start.scm — get the latest Aerial, build it with Guix, and start it.
;;;
;;;   ./start.scm          start with the first Dongle (or the Simulated Device if none)
;;;   ./start.scm --sim    start with the Simulated Device
;;;
;;; Steps:
;;;  1. Find the radio_repo checkout: the one this file sits in, or
;;;     $RADIO_REPO_DIR, or ~/src/radio_repo (cloned if missing).
;;;  2. Pull the latest main (fast-forward only; local changes are never touched).
;;;  3. Build the package from sdr-app/guix.scm (Guix reuses the last build
;;;     when nothing changed, so later starts are quick).
;;;  4. Start Aerial, passing on any arguments.  If the package build fails,
;;;     build with CMake inside 'guix shell -D -f guix.scm' and start that.
;;;
;;; See README.md and spec.md.

(use-modules (ice-9 popen)
             (ice-9 rdelim)
             (srfi srfi-1))

(define repo-url "https://github.com/mauriciosantoshoyos-hub/radio_repo.git")
(define app-folder "sdr-app")

(define (say . parts)
  "Print one progress line made of PARTS."
  (display (string-append "start.scm: " (apply string-append parts)))
  (newline)
  (force-output))

(define (fail . parts)
  "Print an error made of PARTS and exit with status 1."
  (apply say "error: " parts)
  (exit 1))

(define (on-path? program)
  "Return true when PROGRAM can be found on $PATH."
  (search-path (parse-path (or (getenv "PATH") "")) program))

(define (git-command . args)
  "Return a git command line; uses 'guix shell git' when git isn't installed."
  (if (on-path? "git")
      (cons "git" args)
      (append (list "guix" "shell" "git" "--" "git") args)))

(define (run command)
  "Run COMMAND (a list of strings); return true when it exits with status 0."
  (zero? (status:exit-val (apply system* command))))

(define (script-dir)
  "Return the folder this script is in."
  (dirname (canonicalize-path (car (command-line)))))

(define (mkdir-p dir)
  "Create DIR and its parents when missing."
  (unless (or (string-null? dir) (file-exists? dir))
    (mkdir-p (dirname dir))
    (mkdir dir)))

(define (find-checkout)
  "Return the checkout to use: the one around this script, else the configured one."
  (let ((parent (dirname (script-dir))))
    (if (file-exists? (string-append parent "/.git"))
        parent
        (or (getenv "RADIO_REPO_DIR")
            (string-append (getenv "HOME") "/src/radio_repo")))))

(define (ensure-checkout dir)
  "Clone the repo into DIR if it isn't there; otherwise pull the latest main."
  (if (file-exists? (string-append dir "/.git"))
      (begin
        (say "updating " dir)
        (unless (run (git-command "-C" dir "pull" "--ff-only" "origin" "main"))
          ;; Offline, or local commits: keep going with what is already here.
          (say "couldn't pull the latest version; starting the copy already here")))
      (begin
        (say "cloning " repo-url " into " dir)
        (mkdir-p (dirname dir))
        (unless (run (git-command "clone" repo-url dir))
          (fail "couldn't clone the repository (no network?)")))))

(define (build-package guix-file)
  "Build GUIX-FILE with 'guix build -f' and return the package's store path, or #f."
  (say "building with Guix (the first time takes a few minutes)")
  (let* ((pipe (open-pipe* OPEN_READ "guix" "build" "-f" guix-file))
         (lines (let loop ((acc '()))
                  (let ((line (read-line pipe)))
                    (if (eof-object? line) (reverse acc) (loop (cons line acc))))))
         (status (close-pipe pipe))
         (paths (filter (lambda (l) (string-prefix? "/gnu/store/" l)) lines)))
    (and (zero? (status:exit-val status)) (pair? paths) (last paths))))

(define (start-from-source app-dir args)
  "Build APP-DIR with CMake inside a guix shell and start it, passing ARGS."
  (say "the Guix package build failed (messages above); building with CMake instead")
  (chdir app-dir)
  ;; "$@" hands the arguments to Aerial unchanged; the shell never parses them.
  (apply execlp "guix" "guix" "shell" "-D" "-f" "guix.scm" "--"
         "sh" "-c" "cmake -S . -B build && cmake --build build -j && exec ./build/aerial \"$@\""
         "aerial" args))

(define (main args)
  "Update, build and start Aerial; ARGS are passed on to it."
  (unless (on-path? "guix")
    (fail "guix isn't on PATH; this script needs Guix"))
  (let* ((checkout (find-checkout))
         (_ (ensure-checkout checkout))
         (guix-file (string-append checkout "/" app-folder "/guix.scm")))
    (unless (file-exists? guix-file)
      (fail guix-file " is missing"))
    ;; Recordings default to the checkout's ignored sdr-app/exports folder.
    (setenv "AERIAL_EXPORT_DIR" (string-append checkout "/" app-folder "/exports"))
    (let* ((store (build-package guix-file))
           (program (and store (string-append store "/bin/aerial"))))
      (if (and program (file-exists? program))
          (begin
            (say "starting Aerial")
            (apply execl program program args))
          (start-from-source (dirname guix-file) args)))))

(main (cdr (command-line)))
