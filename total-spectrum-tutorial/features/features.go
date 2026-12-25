// Package features holds everything specific to Total Spectrum Tutorial:
// saved course progress and the lab notebook. The lessons themselves are
// part of the web app (see spec.md, "Course").
package features

import "app/internal/core"

// Routes lists every feature's routes.
func Routes() []core.Route {
	var all []core.Route
	all = append(all, progressRoutes()...)
	all = append(all, notesRoutes()...)
	all = append(all, sdrRoutes()...)
	// feature-routes
	return all
}
