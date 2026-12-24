<script lang="ts">
	import type { ArtistAlbum } from '#lib/api/client.js';
	import AlbumCategory from '#lib/features/album/album-category.svelte';

	let { albums }: { albums: ArtistAlbum[] } = $props();
</script>

<!-- The albums that hold one of the tracks of this album, without the related editions (those are
     "Other versions"). Open from the start. -->
<section class="space-y-4 rounded-xl bg-card p-4">
	<AlbumCategory
		title="Appears on"
		{albums}
		view="grid"
		openAll={false}
		startOpen
		resetKey=""
		columns={2}
	/>
</section>
