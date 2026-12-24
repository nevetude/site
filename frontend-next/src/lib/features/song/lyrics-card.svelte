<script lang="ts">
	import Languages from '@lucide/svelte/icons/languages';
	import type { Lyrics, SongDetail } from '#lib/api/client.js';
	import { languageName } from '#lib/utils/albums.js';
	import SongHeading from '#lib/features/song/song-heading.svelte';
	import NotchedCard from '#lib/components/notched-card.svelte';
	import type { SongDraft } from '#lib/features/song/song-draft.svelte.js';

	type Props = {
		song: SongDetail;
		lyrics: Lyrics | null;
		tint: string | undefined;
		draft?: SongDraft | null;
	};

	let { song, lyrics, tint, draft = $bindable(null) }: Props = $props();
</script>

<!-- The language is written out in the bite of the card: 4.11rem is as
     wide as "English" with its icon, so the icon stands almost at the edge. It goes while the page is edited, and the
     corner of the card is whole again. -->
{#snippet language()}
	<span
		title="Language of the song"
		class="flex w-full min-w-0 items-center justify-end gap-1.5 pr-1.5 text-xs text-foreground"
	>
		<Languages class="size-3.5 shrink-0" aria-hidden="true" />
		<span class="truncate">{song.language ? languageName(song.language) : '—'}</span>
	</span>
{/snippet}

<!-- The title and the artists of the song are the top of the card, and the text of the song is under them. -->
<NotchedCard {tint} corner={draft ? undefined : language} bite={draft ? undefined : '4.11rem'}>
	<div class="space-y-6 px-4 pt-1 pb-3">
		<!-- Room on the right for the bite. -->
		<div class={draft ? '' : 'pr-[4.55rem]'}><SongHeading {song} bind:draft /></div>
		<div class="space-y-5">
			<!-- A stub has no text to show: the state itself stands in its place, the same word as in the type of a
			     stub album. No skeleton of a text and no note about it: an empty place says nothing. -->
			{#if song.import_state === 'stub'}
				<p class="pt-1 text-center text-sm text-warning">Stub</p>
			{:else if lyrics}
				{#each lyrics.stanzas as stanza, i (i)}
					<section class="space-y-0.5">
						{#if stanza.title}
							<!-- The name is stored as Genius writes it, in brackets; the page shows it without them. -->
							<h3 class="text-sm font-medium text-subtle">
								{stanza.title.replace(/^\[|\]$/g, '')}
							</h3>
						{/if}
						{#each stanza.lines as line, j (j)}
							<p class="text-[16px] leading-relaxed text-foreground">{line}</p>
						{/each}
					</section>
				{/each}
			{:else if song.instrumental}
				<p class="pt-1 text-center text-xs text-subtle">Instrumental</p>
			{/if}
		</div>
	</div>
</NotchedCard>
