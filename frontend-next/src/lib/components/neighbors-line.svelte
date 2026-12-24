<script module lang="ts">
	export type Neighbor = {
		id: number;
		base_name: string;
		variant: string | null;
		cover_thumbnail_url: string | null;
		cover_explicit: boolean;
	};
</script>

<script lang="ts">
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import CoverPlaceholder from '#lib/components/cover-placeholder.svelte';
	import { isDefaultCover } from '#lib/utils/albums.js';

	// The line of the page, on its right: a neighbor on the left and a neighbor on the right, in the look of the
	// breadcrumbs. The arrows of the keyboard go the way of the sides: left to the left one, right to the right one.
	// What the sides mean (the newer and the older release, the earlier and the later track) is for the page to
	// decide; `route` is the page a neighbor leads to.
	let {
		left,
		right,
		label,
		route,
		off = false
	}: {
		left: Neighbor | null;
		right: Neighbor | null;
		label: string;
		route: '/albums/[id]' | '/songs/[id]';
		off?: boolean;
	} = $props();

	const link = (id: number) => resolve(route, { id: String(id) });

	// Not while something is typed, in a player or in a menu, and not with a key held for something else.
	function key(event: KeyboardEvent) {
		if (off || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
		const target = event.target as HTMLElement;
		if (
			target.closest(
				'input, textarea, select, iframe, [contenteditable], [role=menu], [role=listbox]'
			)
		)
			return;
		const to = event.key === 'ArrowLeft' ? left : event.key === 'ArrowRight' ? right : null;
		if (to) void goto(link(to.id));
	}
</script>

<svelte:window onkeydown={key} />

<!-- A small cover: only blurred (there is no room for the eye); with no cover of its own, a grey box. -->
{#snippet cover(item: Neighbor)}
	<span class="relative size-5 shrink-0 overflow-hidden rounded-sm">
		{#if isDefaultCover(item.cover_thumbnail_url)}
			<CoverPlaceholder class="size-3" />
		{:else}
			<img
				src={item.cover_thumbnail_url}
				alt=""
				class="size-full object-cover {item.cover_explicit ? 'scale-110 blur-xs' : ''}"
			/>
		{/if}
	</span>
{/snippet}

<!-- The arrow of a side, of the size and weight of the separators of the breadcrumbs but drawn wider. It lives inside
     the link of its name, so a click on it walks too and the hover lights up the name and the arrow as one. -->
{#snippet arrow(backwards: boolean)}
	<svg
		viewBox="0 0 24 24"
		class="size-3.5 shrink-0"
		fill="none"
		stroke="currentColor"
		stroke-width="2"
		stroke-linecap="round"
		stroke-linejoin="round"
		aria-hidden="true"
	>
		{#if backwards}
			<path d="m16 18-8-6 8-6" />
		{:else}
			<path d="m8 18 8-6-8-6" />
		{/if}
	</svg>
{/snippet}

{#snippet side(item: Neighbor, backwards: boolean)}
	<a
		href={link(item.id)}
		title="{item.base_name}{item.variant ? ` ${item.variant}` : ''}"
		class="flex min-w-0 items-center gap-1.5 transition-colors hover:text-foreground {backwards
			? ''
			: 'justify-end'}"
	>
		{#if !backwards}{@render arrow(false)}{/if}
		{#if backwards && item.cover_thumbnail_url}
			{@render cover(item)}
		{/if}
		<span class="truncate">{item.base_name}</span>
		{#if !backwards && item.cover_thumbnail_url}
			{@render cover(item)}
		{/if}
		{#if backwards}{@render arrow(true)}{/if}
	</a>
{/snippet}

<!-- The two names take the whole line, each pressed to its own edge and cut when long, with its arrow held right
     against it on the inner side. A place with no neighbor is left empty, and the other half does not move. As wide
     as the rating column beside it (`--neighbors-w`, set by the page); 400px where the page does not measure one. -->
<nav
	aria-label={label}
	class="grid w-[400px] max-w-full grid-cols-[minmax(0,1fr)_minmax(0,1fr)] items-center gap-2 text-sm text-muted-foreground min-[1200px]:w-[var(--neighbors-w,400px)]"
>
	<div class="flex min-w-0">
		{#if left}{@render side(left, true)}{/if}
	</div>
	<div class="flex min-w-0 justify-end">
		{#if right}{@render side(right, false)}{/if}
	</div>
</nav>
