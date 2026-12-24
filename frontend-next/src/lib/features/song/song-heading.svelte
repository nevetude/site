<script lang="ts">
	import type { SongDetail } from '#lib/api/client.js';
	import { onDestroy } from 'svelte';
	import ArtistListEditor from '#lib/features/edit/artist-list-editor.svelte';
	import { ArtistDrag, type DraftArtist } from '#lib/features/edit/artist-drag.svelte.js';
	import TitleFields from '#lib/features/edit/title-fields.svelte';
	import type { SongDraft } from '#lib/features/song/song-draft.svelte.js';
	import { songProducers } from '#lib/features/song/song.js';
	import ArtistLinks from '#lib/components/artist-links.svelte';
	import EntityTitle from '#lib/components/entity-title.svelte';
	import ExplicitMark from '#lib/components/explicit-mark.svelte';

	// `draft`: the page is being edited, and the title and the artists are fields.
	let { song, draft = $bindable(null) }: { song: SongDetail; draft?: SongDraft | null } = $props();

	// A chip goes to a place in the other list or back into its own; the draft holds the order it was dropped in.
	const drag = new ArtistDrag((artist, from, to, index) => {
		if (!draft) return;
		const without = (list: DraftArtist[]) => list.filter((a) => a.id !== artist.id);
		const next = without(to === 'artists' ? draft.artists : draft.featured);
		next.splice(Math.min(index, next.length), 0, artist);
		if (to === 'artists') draft.artists = next;
		else draft.featured = next;
		if (from !== to) {
			if (from === 'artists') draft.artists = without(draft.artists);
			else draft.featured = without(draft.featured);
		}
	});
	onDestroy(() => drag.destroy());

	const tooltip = $derived(
		[song.base_name, song.variant, song.disambiguator].filter(Boolean).join(' ')
	);
	const producers = $derived(songProducers(song));
	const producerNames = $derived(producers.map((artist) => artist.base_name).join(', '));
	const restProducers = $derived(
		producers
			.slice(1)
			.map((artist) => artist.base_name)
			.join(', ')
	);
	// In view mode the card pads its right side for the language bite; the producer and the guests reach the edge.
	const edge = $derived(draft ? '' : 'mr-[-4.55rem]');
</script>

{#snippet editTitle()}
	<TitleFields bind:draft placeholder="subtitle" compact />
{/snippet}

<!-- The artists and the guests: each list takes the width of the head and the chips wrap in it; the guests start with the
     word "feature" and the plus after them adds one. -->
{#snippet editArtists()}
	{#if draft}
		<div class="flex min-w-0 flex-col items-stretch gap-1.5">
			<ArtistListEditor bind:artists={draft.artists} label="the artists" list="artists" {drag} />
			<ArtistListEditor bind:artists={draft.featured} label="the guests" list="featured" {drag} />
		</div>
	{/if}
{/snippet}

<!-- The title of the song and its artists: what stands at the top of the header, with or without a container around it. -->
<EntityTitle
	title={song.base_name}
	{tooltip}
	genius={song.genius_url}
	edit={draft ? editTitle : undefined}
	editChildren={draft ? editArtists : undefined}
	wrap
>
	{#snippet after()}
		{#if song.variant}<span class="font-normal text-subtle">{song.variant}</span>{/if}
		{#if song.explicit}<ExplicitMark class="ml-2 inline-block size-4 text-muted-foreground" />{/if}
		{#if song.disambiguator}
			<span class="text-base font-normal text-subtle">{song.disambiguator}</span>
		{/if}
	{/snippet}
	<!-- The guests start on a line of their own, below the artists and the producer, and take four full-width lines
	     at most. The producer is the grey text at the right edge, on the line of the artists: the first one is always
	     shown whole, the rest give their width to the artists first and are cut. The artists stay on one line. -->
	<div class="flex items-baseline gap-3">
		<p class="min-w-0 flex-auto truncate"><ArtistLinks artists={song.artists} tinted /></p>
		{#if producers.length}
			<span
				class="{producers.length === 1
					? edge
					: ''} min-w-0 max-w-full shrink-0 truncate text-[15px] font-normal text-muted-foreground"
				title={producerNames}>{producers[0].base_name}</span
			>
			{#if restProducers}
				<!-- A negative margin takes back the gap between the two parts: they are written as one list. -->
				<span
					class="{edge} -ml-3 min-w-0 shrink-[999] truncate text-[15px] font-normal text-muted-foreground"
					title={producerNames}>, {restProducers}</span
				>
			{/if}
		{/if}
	</div>
	{#if song.featured.length}
		<!-- Same as the producer: in view mode the guests run to the card edge, not to the language-bite padding. -->
		<p class="{edge} line-clamp-4 text-[15px]">
			<ArtistLinks artists={song.featured} />
		</p>
	{/if}
</EntityTitle>
