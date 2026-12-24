<script lang="ts">
	import { resolve } from '$app/paths';
	import { api, type ArtistAlbum } from '#lib/api/client.js';
	import Thumb from '#lib/components/thumb.svelte';
	import { albumTypeName } from '#lib/utils/albums.js';
	import { formatFullDate } from '#lib/utils/format.js';

	// The newest release of the artist: the same rule as the releases block (their own, released only), so the card
	// never shows an album that the block hides.
	let { artistId }: { artistId: number } = $props();

	let album = $state<ArtistAlbum | null>(null);

	$effect(() => {
		let mine = true;
		void api
			.GET('/api/v1/artists/{artist_id}/albums', {
				params: {
					path: { artist_id: artistId },
					query: { primary: true, sort: 'released', order: 'desc', limit: 1 }
				}
			})
			.then(({ data }) => {
				if (mine) album = data?.items?.[0] ?? null;
			});
		return () => {
			mine = false;
		};
	});

	const meta = $derived(
		album
			? [
					album.album_type && albumTypeName(album.album_type),
					formatFullDate(album.release_date, album.release_date_precision)
				]
					.filter(Boolean)
					.join(' · ')
			: ''
	);
</script>

{#if album}
	<section aria-label="Latest release" class="relative rounded-xl bg-card p-2.5">
		<!-- Two marks over the top edge on the right: the caption and the red "New", whose end is in the corner
		     of the container, sticking out of the frame. -->
		<div class="absolute -top-[11px] -right-[7px] z-10 flex items-center gap-1.5">
			<span
				class="inline-flex h-[22px] items-center rounded-full bg-subtle px-2.5 text-xs font-semibold whitespace-nowrap text-white"
				>Latest release</span
			>
			<span
				class="inline-flex h-[22px] items-center rounded-full bg-destructive px-2.5 text-xs font-semibold whitespace-nowrap text-white"
				>New</span
			>
		</div>
		<!-- The name pressed to the top, then the artists and the label; the type with the date stands on the
		     same lower edge as the cover, the rows spread evenly between them. -->
		<a
			href={resolve('/albums/[id]', { id: String(album.id) })}
			class="flex items-stretch gap-3"
		>
			<Thumb src={album.cover_thumbnail_url} name={album.base_name} class="size-20" />
			<span class="flex min-w-0 flex-col justify-between">
				<span class="block truncate text-sm font-semibold text-foreground"
					>{album.base_name}{#if album.variant}<span class="font-normal text-subtle"
							> {album.variant}</span
						>{/if}</span
				>
				{#if album.artists.length}
					<span class="block truncate text-xs text-muted-foreground"
						>{album.artists.join(', ')}</span
					>
				{/if}
				{#if album.labels.length}
					<span class="block truncate text-xs text-muted-foreground"
						>{album.labels.join(', ')}</span
					>
				{/if}
				{#if meta}<span class="block truncate text-xs text-subtle">{meta}</span>{/if}
			</span>
		</a>
	</section>
{/if}
