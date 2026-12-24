<script lang="ts">
	import { resolve } from '$app/paths';
	import ExtLink from '#lib/components/ext-link.svelte';

	// Names of artists as links, separated by grey commas. A comma is followed by a zero-width break opportunity
	// and a gap, so that a multi-line list can wrap between names. The name of a stub artist leads to Genius: its
	// page here is nearly empty.
	type Props = {
		artists: {
			id: number;
			base_name: string;
			genius_url?: string | null;
			import_state?: string;
		}[];
		tinted?: boolean;
	};

	let { artists, tinted = false }: Props = $props();
</script>

{#each artists as artist, i (artist.id)}{#if i}<span class="mr-[0.3em] text-subtle">,</span><wbr
		/>{/if}{#if artist.import_state === 'stub' && artist.genius_url}
		<ExtLink
			href={artist.genius_url}
			class={tinted ? 'text-(--name-tint)' : ''}
			style={tinted ? `--name-tint: var(--artist-color-${i + 1},var(--artist-color))` : undefined}
			>{artist.base_name}</ExtLink
		>
	{:else}
		<a
			href={resolve('/artists/[id]', { id: String(artist.id) })}
			class={tinted ? 'text-(--name-tint)' : ''}
			style:--name-tint={tinted ? `var(--artist-color-${i + 1},var(--artist-color))` : undefined}
			>{artist.base_name}</a
		>
	{/if}{/each}
