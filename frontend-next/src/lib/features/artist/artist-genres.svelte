<script lang="ts">
	import type { ArtistDetail } from '#lib/api/client.js';
	import ClampList from '#lib/components/clamp-list.svelte';
	import CountChip from '#lib/components/count-chip.svelte';

	let { genres }: { genres: ArtistDetail['genres'] } = $props();
</script>

<!-- The genres of the songs of the artist as tiles with the number of songs; two rows, the rest opens over the page. -->
{#if genres.length}
	<section aria-label="Genres" class="space-y-2">
		<h2 class="text-[13px] font-semibold text-subtle">Genres</h2>
		<ClampList items={genres} lines={2} tiles float>
			{#snippet item({ genre, songs })}<CountChip label={genre} count={songs} />{/snippet}
		</ClampList>
	</section>
{/if}
