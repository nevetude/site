<script lang="ts">
	import X from '@lucide/svelte/icons/x';
	import { Button } from '#lib/components/ui/button/index.js';
	import ArtistPick from '#lib/features/edit/artist-pick.svelte';
	import type {
		ArtistDrag,
		ArtistList,
		DraftArtist
	} from '#lib/features/edit/artist-drag.svelte.js';

	// A list of artists in the order they are shown (the artists of a song, or its guests): each is taken with the pointer
	// and carried to a place in either list, as a release is carried between the categories of an artist, and is taken
	// out by the button that shows when the pointer is on it. An artist of the library is added by search. The guests
	// start with the word "feature", in the same line, and the plus after them adds one. The chips wrap into as many
	// lines as they need.
	type Props = {
		artists: DraftArtist[];
		label: string;
		list: ArtistList;
		drag: ArtistDrag;
	};

	let { artists = $bindable(), label, list, drag }: Props = $props();

	// The caret stands where the artist in the hand would go, when the pointer is over this list.
	const caret = $derived(drag.over?.list === list ? drag.over.index : -1);

	function add(artist: DraftArtist) {
		if (artists.some((a) => a.id === artist.id)) return;
		artists = [...artists, artist];
	}
</script>

<div class="flex min-w-0 flex-wrap items-center gap-1" data-artists={list}>
	{#if list === 'featured'}
		<span class="text-sm text-muted-foreground">feature</span>
	{/if}
	<!-- The chips are the items of the wrapped line themselves, so the plus stands after the last of them. -->
	<ul class="contents" aria-label={label}>
		{#each artists as artist, i (artist.id)}
			{#if caret === i}
				<li class="h-4 w-0.5 shrink-0 rounded-full bg-foreground/60" aria-hidden="true"></li>
			{/if}
			<li
				data-artist={artist.id}
				class="group/chip relative inline-flex h-7 min-w-14 shrink-0 cursor-grab touch-none items-center rounded-md bg-foreground/20 px-4 text-sm transition-opacity duration-200 select-none {drag
					.artist?.id === artist.id
					? 'opacity-30'
					: ''} {drag.landing === `${list}|${artist.id}` ? 'opacity-0' : ''}"
				ondragstart={(event) => event.preventDefault()}
				onpointerdown={(event) => drag.press(event, artist, list, i, event.currentTarget)}
			>
				<span class="chip-name grow whitespace-nowrap" title={artist.base_name}
					>{artist.base_name}</span
				>
				<Button
					variant="close"
					class="absolute inset-y-0 right-0 h-auto w-7 p-0 opacity-0 transition-opacity group-hover/chip:opacity-100 focus-visible:opacity-100"
					aria-label="Take {artist.base_name} out of {label}"
					onpointerdown={(event) => event.stopPropagation()}
					onclick={() => (artists = artists.filter((a) => a !== artist))}
					><X class="size-3.5" /></Button
				>
			</li>
		{/each}
		{#if caret === artists.length}
			<li class="h-4 w-0.5 shrink-0 rounded-full bg-foreground/60" aria-hidden="true"></li>
		{/if}
	</ul>
	<ArtistPick
		label="Add to {label}"
		buttonLabel="Add to {label}"
		placeholder="add an artist"
		button=""
		compact
		onpick={add}
	/>
</div>
