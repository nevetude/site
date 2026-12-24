<script lang="ts">
	import { page } from '$app/state';
	import { api } from '#lib/api/client.js';
	import { BLOCKS } from '#lib/features/home/artists.js';
	import ArtistBlock from '#lib/features/home/artist-block.svelte';

	// The search of the header is the query of the page: every block reads the artists that match it in its category.
	// A shallow navigation leaves `page.url` as it was and puts its target in `page.shallow`.
	const url = $derived(page.shallow?.url ?? page.url);
	const q = $derived(url.searchParams.get('q')?.trim() ?? '');

	// Whether anything matches at all: every artist is in exactly one block, so the plain list answers for all of them.
	let matches = $state<number | null>(null);
	$effect(() => {
		matches = null;
		if (!q) return;
		let mine = true;
		void api.GET('/api/v1/artists', { params: { query: { q, limit: 1 } } }).then(({ data }) => {
			if (mine) matches = data?.total ?? null;
		});
		return () => {
			mine = false;
		};
	});
</script>

<div class="space-y-10">
	{#each BLOCKS as block (block.id)}
		<ArtistBlock {block} {q} />
	{/each}
	{#if matches === 0}
		<p class="rounded-xl bg-card p-6 text-center text-sm text-subtle">
			Nothing found for “{q}”.
		</p>
	{/if}
</div>
