<script lang="ts">
	import BadgeCheck from '@lucide/svelte/icons/badge-check';
	import { resolve } from '$app/paths';
	import type { ArtistCard } from '#lib/api/client.js';
	import ArtistTypeCycle from '#lib/components/artist-type-cycle.svelte';
	import FavoriteToggle from '#lib/components/favorite-toggle.svelte';
	import ExtLink from '#lib/components/ext-link.svelte';
	import Thumb from '#lib/components/thumb.svelte';
	import { formatCount } from '#lib/utils/format.js';
	import { session } from '#lib/utils/session.svelte.js';

	let { artist }: { artist: ArtistCard } = $props();
</script>

<!-- The whole card opens our page of the artist (a link stretched over it); the name and the star sit above that link
     and keep their own click. On a narrow screen the card stands upright, so two of them fit in a row. -->
<article class="relative flex flex-col gap-3 rounded-xl bg-card p-3 hover:bg-muted/60 sm:flex-row">
	<a
		href={resolve('/artists/[id]', { id: String(artist.id) })}
		aria-label="Open {artist.base_name}"
		class="absolute inset-0 rounded-xl"
	></a>

	<Thumb
		src={artist.cover_url}
		name={artist.base_name}
		class="aspect-square h-auto w-full shrink-0 rounded-lg text-2xl sm:aspect-auto sm:size-14 sm:text-lg"
	/>

	<div class="pointer-events-none flex min-w-0 flex-1 flex-col">
		<div class="flex min-h-7 items-center gap-2">
			<h3 class="flex min-w-0 items-center gap-1.5 font-medium text-foreground">
				{#if artist.genius_url}
					<ExtLink
						href={artist.genius_url}
						class="pointer-events-auto relative truncate hover:underline"
					>
						{artist.base_name}
					</ExtLink>
				{:else}
					<span class="truncate">{artist.base_name}</span>
				{/if}
				{#if artist.is_verified}
					<BadgeCheck class="size-4 shrink-0 text-foreground/70" aria-label="Verified" />
				{/if}
			</h3>
			<div class="pointer-events-auto ml-auto flex shrink-0 items-center">
				<FavoriteToggle
					geniusId={artist.genius_id}
					name={artist.base_name}
					auto={artist.artist_type === 'collective'}
				/>
			</div>
		</div>

		<!-- The type, the tracks and the followers on one line at the bottom: a press on the type changes it in place,
		     and the card stays where it is until the page is read again. Only the type takes clicks, the rest of the
		     line goes to the card link. -->
		<div
			class="relative mt-2 flex h-5 items-center gap-2 text-xs text-foreground/50 tabular-nums sm:mt-auto"
		>
			{#if session.canEdit}
				<span class="pointer-events-auto"><ArtistTypeCycle {artist} /></span>
			{/if}
			<span class="hidden sm:inline">
				{#if artist.tracks_count}
					{artist.tracks_count}
					{artist.tracks_count === 1 ? 'track' : 'tracks'}
				{/if}
			</span>
			{#if artist.followers_count}
				<span class="ml-auto" title="Followers">
					<span class="sr-only">Followers</span>
					{formatCount(artist.followers_count)}
				</span>
			{/if}
		</div>
	</div>
</article>
