<script lang="ts">
	import '../app.css';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import Search from '@lucide/svelte/icons/search';
	import { onDestroy, untrack } from 'svelte';
	import { Input } from '#lib/components/ui/input/index.js';
	import { favorites } from '#lib/utils/favorites.svelte.js';
	import { session } from '#lib/utils/session.svelte.js';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();

	const links = [
		{ href: '/import', label: 'Import' },
		{ href: '/collectives', label: 'Lists' }
	] as const;

	void session.load();
	void favorites.load();

	// The search of the home page is the query of its URL: `?q=`. Typing rewrites it without a navigation, so the page
	// under the field reads the new text and shows the matches in its blocks.
	// A shallow navigation leaves `page.url` as it was and puts its target in `page.shallow`.
	const at = $derived(page.shallow?.url ?? page.url);
	const home = $derived(at.pathname === '/');
	const query = $derived(at.searchParams.get('q') ?? '');
	let text = $state(untrack(() => query));
	let timer: ReturnType<typeof setTimeout> | undefined;

	$effect(() => {
		text = query;
	});

	function changed() {
		clearTimeout(timer);
		timer = setTimeout(() => void search(text), 250);
	}

	async function search(value: string) {
		if (!home) return;
		const next = new URL(at.href);
		const q = value.trim();
		if (q) next.searchParams.set('q', q);
		else next.searchParams.delete('q');
		if (next.href === at.href) return;
		await goto(next, { shallow: true, replace: true });
	}

	onDestroy(() => clearTimeout(timer));
</script>

<svelte:head>
	<title>Music</title>
</svelte:head>

<header class="sticky top-0 z-20 border-b bg-background/85 backdrop-blur">
	<div class="mx-auto flex h-12 max-w-page items-center gap-8 px-6">
		<a href={resolve('/')} class="font-semibold tracking-tight">Music</a>
		<nav class="flex gap-5 text-sm">
			{#each links as link (link.href)}
				<a
					href={resolve(link.href)}
					aria-current={page.url.pathname.startsWith(link.href) ? 'page' : undefined}
					class="text-subtle hover:text-foreground aria-[current=page]:text-foreground"
				>
					{link.label}
				</a>
			{/each}
		</nav>
		{#if home}
			<div class="relative ml-auto w-64">
				<Input
					bind:value={text}
					oninput={changed}
					type="search"
					placeholder="Search"
					aria-label="Search every category"
					class="pr-9"
				/>
				<span class="pointer-events-none absolute inset-y-0 right-3 flex items-center text-subtle">
					<Search class="size-4" />
				</span>
			</div>
		{/if}
	</div>
</header>

<!-- Every page starts 1.75rem under the header: its first block (the cover, the form), or the heading if there is no
     cover. The breadcrumbs stand in that room (`Breadcrumbs`), so a page with them and a page without them start at
     the same height. -->
<main class="relative mx-auto max-w-page px-6 pt-8 pb-8">
	{@render children()}
</main>
