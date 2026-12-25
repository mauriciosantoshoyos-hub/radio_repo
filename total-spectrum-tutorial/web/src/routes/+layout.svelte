<!-- Core file. Loads the session and shows sign-in pages to signed-out visitors. -->
<script>
	import '../app.css';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api } from '#lib/api.js';
	import { nav, title } from '#lib/app.js';
	import { session } from '#lib/session.svelte.js';

	let { children } = $props();
	const open = ['/login', '/forgot', '/reset'];
	let isOpen = $derived(open.includes(page.url.pathname));
	let links = $derived([
		...nav,
		...(session.user?.is_admin ? [{ href: '/admin', label: 'Users' }] : []),
		{ href: '/account', label: 'Account' }
	]);

	async function load() {
		session.offline = false;
		try {
			session.user = (await api('GET', '/api/me')).user;
		} catch {
			session.offline = true;
		}
	}
	load();

	// Hiding pages here is for convenience. The server checks every request.
	$effect(() => {
		if (session.user === null && !isOpen) goto('/login', { replaceState: true });
	});

	async function signOut() {
		await api('POST', '/api/logout').catch(() => {});
		location.assign('/login'); // a full load also clears data held in memory
	}
</script>

<svelte:head><title>{title}</title></svelte:head>

<header>
	<strong>{title}</strong>
	{#if session.user}
		{#each links as l (l.href)}
			<a href={l.href} aria-current={page.url.pathname === l.href ? 'page' : undefined}>{l.label}</a>
		{/each}
		<button class="quiet" onclick={signOut}>Sign out</button>
	{/if}
</header>

<main>
	{#if isOpen || session.user}
		{@render children()}
	{:else if session.offline}
		<h1>You are offline</h1>
		<p>Connect to the internet to see your data.</p>
		<button onclick={load}>Try again</button>
	{/if}
</main>
