// Pure helpers that turn numbers into SVG drawing commands for the demos.

/**
 * Return an SVG path that draws values left to right across a box.
 * @param {number[]} values the points, evenly spaced
 * @param {number} width box width in SVG units
 * @param {number} height box height in SVG units
 * @param {number} min value drawn at the bottom
 * @param {number} max value drawn at the top
 */
export function linePath(values, width, height, min, max) {
	if (values.length < 2 || max === min) return '';
	const dx = width / (values.length - 1);
	return values
		.map((v, i) => {
			const y = height - ((Math.min(max, Math.max(min, v)) - min) / (max - min)) * height;
			return `${i ? 'L' : 'M'}${(i * dx).toFixed(1)},${y.toFixed(1)}`;
		})
		.join('');
}

/**
 * Return the x position of a value on a logarithmic axis.
 * @param {number} v the value (above 0)
 * @param {number} lo value at x = 0
 * @param {number} hi value at x = width
 * @param {number} width axis length
 */
export const logX = (v, lo, hi, width) => ((Math.log10(v) - Math.log10(lo)) / (Math.log10(hi) - Math.log10(lo))) * width;

/**
 * Return the x position of a value on a straight axis.
 * @param {number} v the value
 * @param {number} lo value at x = 0
 * @param {number} hi value at x = width
 * @param {number} width axis length
 */
export const linX = (v, lo, hi, width) => ((v - lo) / (hi - lo)) * width;

/**
 * Return the smallest and largest of some numbers, padded so a flat line
 * still gets a box.
 * @param {number[]} values the numbers
 */
export function range(values) {
	const lo = Math.min(...values);
	const hi = Math.max(...values);
	return lo === hi ? [lo - 1, hi + 1] : [lo, hi];
}
