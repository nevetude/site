<script lang="ts">
	import type { Snippet } from 'svelte';
	import { SvelteMap } from 'svelte/reactivity';
	import { api, type ArtistDetail, type ArtistRef } from '#lib/api/client.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import Thumb from '#lib/components/thumb.svelte';
	import { cn } from '#lib/utils/cn.js';
	import { formatCount } from '#lib/utils/format.js';
	import { openPopover } from '#lib/utils/popover.js';

	// The name of an artist, with a card beside it: a bigger picture, the biography and the other names. The card is read
	// the first time the name is pointed at (or focused), so a table of twenty rows asks for twenty pages only when they
	// are looked at, and each artist once.
	type Props = { artist: ArtistRef; class?: string; children: Snippet };

	let { artist, class: className, children }: Props = $props();

	const SHOW_MS = 140;
	const HIDE_MS = 180;
	const details = new SvelteMap<number, ArtistDetail>();

	let anchor = $state<HTMLSpanElement>();
	let card = $state<HTMLDivElement>();
	let shown = $state<ArtistDetail | null>(null);
	let open = $state(false);
	let showTimer: ReturnType<typeof setTimeout> | undefined;
	let hideTimer: ReturnType<typeof setTimeout> | undefined;
	let close: (() => void) | null = null;
	let hovering = false;

	const typeName = (type: string) => type[0].toUpperCase() + type.slice(1);

	const aka = $derived.by(() => {
		if (!shown) return [];
		const names = [...shown.aliases, ...shown.nicknames.map((one) => one.name)];
		return [...new Set(names.filter((name) => name && name !== shown!.base_name))].slice(0, 12);
	});

	const works = $derived.by(() => {
		if (!shown) return [];
		return [
			shown.albums_count && `${shown.albums_count} albums`,
			shown.songs_count && `${shown.songs_count} songs`
		].filter((one) => one) as string[];
	});

	async function detail(id: number) {
		const known = details.get(id);
		if (known) return known;
		const { data } = await api.GET('/api/v1/artists/{artist_id}', {
			params: { path: { artist_id: id } }
		});
		if (data) details.set(id, data);
		return data ?? null;
	}

	function hide() {
		clearTimeout(showTimer);
		showTimer = undefined;
		open = false;
		close?.();
		close = null;
	}

	function reveal() {
		hovering = true;
		clearTimeout(hideTimer);
		if (open || showTimer !== undefined) return;
		const id = artist.id;
		showTimer = setTimeout(async () => {
			showTimer = undefined;
			const data = await detail(id);
			if (!data || !hovering || open || id !== artist.id || !anchor || !card) return;
			shown = data;
			close = openPopover(card, anchor, hide, false);
			open = true;
		}, SHOW_MS);
	}

	function conceal() {
		hovering = false;
		clearTimeout(showTimer);
		showTimer = undefined;
		clearTimeout(hideTimer);
		hideTimer = setTimeout(hide, HIDE_MS);
	}

	function keep() {
		hovering = true;
		clearTimeout(hideTimer);
		clearTimeout(showTimer);
		showTimer = undefined;
	}

	function concealFocus(event: FocusEvent) {
		const next = event.relatedTarget;
		if (next instanceof Node && (anchor?.contains(next) || card?.contains(next))) return;
		conceal();
	}

	$effect(() => () => {
		clearTimeout(showTimer);
		clearTimeout(hideTimer);
		close?.();
	});
</script>

<span
	bind:this={anchor}
	role="group"
	class={cn('inline-flex min-w-0 items-center gap-2', className)}
	onmouseenter={reveal}
	onmouseleave={conceal}
	onfocusin={reveal}
	onfocusout={concealFocus}
>
	{@render children()}
</span>

<div
	bind:this={card}
	popover="manual"
	role="tooltip"
	aria-label="About {artist.base_name}"
	class="popup max-h-[min(34rem,calc(100vh-1rem))] w-[26rem] max-w-[calc(100vw-1rem)] p-3"
	onmouseenter={keep}
	onmouseleave={conceal}
>
	{#if shown}
		<div class="flex gap-3">
			<Thumb src={shown.cover_url} name={shown.base_name} class="size-24" />
			<div class="min-w-0 flex-1 space-y-1">
				<p class="truncate text-sm leading-tight font-semibold">{shown.base_name}</p>
				{#if shown.disambiguator}
					<p class="truncate text-[11px] text-subtle">{shown.disambiguator}</p>
				{/if}
				{#if shown.real_name}
					<p class="truncate text-xs text-muted-foreground">{shown.real_name}</p>
				{/if}
				<p class="flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-subtle">
					{#if shown.artist_type}<span>{typeName(shown.artist_type)}</span>{/if}
					{#if works.length}<span>{works.join(' · ')}</span>{/if}
					{#if shown.followers_count}
						<span>{formatCount(shown.followers_count)} followers</span>
					{/if}
					{#if shown.import_state === 'stub'}<Badge variant="warning">Stub</Badge>{/if}
				</p>
			</div>
		</div>

		{#if aka.length}
			<p class="mt-3 text-[11px] font-medium tracking-wide text-subtle uppercase">Also known as</p>
			<div class="mt-1 flex flex-wrap gap-1">
				{#each aka as name (name)}
					<Badge>{name}</Badge>
				{/each}
			</div>
		{/if}

		<p class="mt-3 line-clamp-6 text-xs leading-relaxed whitespace-pre-line text-muted-foreground">
			{shown.description || 'No biography in the library yet.'}
		</p>
	{/if}
</div>
