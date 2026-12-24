<script lang="ts">
	import { resolve } from '$app/paths';
	import type { CreditGroup } from '#lib/api/client.js';
	import ClampList from '#lib/components/clamp-list.svelte';
	import ExtLink from '#lib/components/ext-link.svelte';

	// `main`: the artists of the album, in whatever role they are credited their name gets the colour of its place.
	// The name of a stub artist leads to Genius: its page here is nearly empty.
	let { artists, main }: { artists: CreditGroup['artists']; main: { id: number }[] } = $props();
</script>

<ClampList items={artists} lines={2}>
	{#snippet item({ artist, tracks })}
		{@const place = main.findIndex(({ id }) => id === artist.id) + 1}
		{@const tint = place
			? `--name-tint: var(--artist-color-${place},var(--artist-color))`
			: undefined}
		{@const tip = tracks === null ? undefined : `${tracks} ${tracks === 1 ? 'track' : 'tracks'}`}
		{#if artist.import_state === 'stub' && artist.genius_url}
			<ExtLink
				href={artist.genius_url}
				title={tip}
				class={place ? 'text-(--name-tint)' : ''}
				style={tint}>{artist.base_name}</ExtLink
			>
		{:else}
			<a
				href={resolve('/artists/[id]', { id: String(artist.id) })}
				title={tip}
				class={place ? 'text-(--name-tint)' : ''}
				style:--name-tint={place ? `var(--artist-color-${place},var(--artist-color))` : undefined}
				>{artist.base_name}</a
			>
		{/if}
	{/snippet}
</ClampList>
