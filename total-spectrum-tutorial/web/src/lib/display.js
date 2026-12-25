// Display choices: Light or Dark, and the text size, kept per browser in
// localStorage (see spec.md, "Display"). The pure part is here; the page
// applies the result.

export const FONT_MIN = 12;
export const FONT_MAX = 28;
export const FONT_DEFAULT = 16;

/**
 * Return the display choices from saved text.
 * @param {string} theme saved 'light', 'dark' or '' (follow the system)
 * @param {string} font saved text size in pixels, or ''
 * @returns {{theme: 'light'|'dark'|'system', font: number}}
 */
export function readDisplay(theme, font) {
	const size = parseInt(font, 10);
	return {
		theme: theme === 'light' || theme === 'dark' ? theme : 'system',
		font: size >= FONT_MIN && size <= FONT_MAX ? size : FONT_DEFAULT
	};
}

/**
 * Return a text size one step bigger or smaller, kept within the limits.
 * @param {number} font current size in pixels
 * @param {number} step +1 or -1 (one pixel per press)
 */
export const stepFont = (font, step) => Math.min(FONT_MAX, Math.max(FONT_MIN, font + step));

/**
 * Return 'dark' or 'light' for a choice, given whether the system is dark.
 * @param {'light'|'dark'|'system'} theme the choice
 * @param {boolean} systemDark what the operating system prefers
 */
export const resolveTheme = (theme, systemDark) => (theme === 'system' ? (systemDark ? 'dark' : 'light') : theme);
