<!-- Display choices: Light or Dark and text size, remembered in this browser. -->
<script>
	import { readDisplay, stepFont, resolveTheme, FONT_DEFAULT } from '#lib/display.js';

	const load = (/** @type {string} */ k) => { try { return localStorage.getItem(k) || ''; } catch { return ''; } };
	const store = (/** @type {string} */ k, /** @type {string} */ v) => { try { localStorage.setItem(k, v); } catch { /* private mode: the choice lasts until reload */ } };
	let d = $state(readDisplay(load('tst.theme'), load('tst.font')));

	$effect(() => {
		const root = document.documentElement;
		root.dataset.theme = resolveTheme(d.theme, matchMedia('(prefers-color-scheme: dark)').matches);
		root.style.fontSize = `${d.font}px`;
		store('tst.theme', d.theme === 'system' ? '' : d.theme);
		store('tst.font', String(d.font));
	});
</script>

<h1>Display</h1>
<h2>Theme</h2>
<div class="chips">
	<button aria-pressed={d.theme === 'light'} onclick={() => (d.theme = 'light')}>Light</button>
	<button aria-pressed={d.theme === 'dark'} onclick={() => (d.theme = 'dark')}>Dark</button>
	<button aria-pressed={d.theme === 'system'} onclick={() => (d.theme = 'system')}>Follow my system</button>
</div>
<h2>Text size</h2>
<div class="chips">
	<button onclick={() => (d.font = stepFont(d.font, -1))} aria-label="Smaller text">A−</button>
	<button onclick={() => (d.font = stepFont(d.font, 1))} aria-label="Larger text">A+</button>
	<button class="quiet" onclick={() => (d.font = FONT_DEFAULT)}>Reset</button>
	<span class="muted">{d.font} px</span>
</div>
<p class="small muted">Both choices are remembered in this browser.</p>
