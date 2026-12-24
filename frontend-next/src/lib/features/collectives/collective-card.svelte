<script lang="ts">
	import { resolve } from '$app/paths';
	import X from '@lucide/svelte/icons/x';
	import { api, type CollectiveCard } from '#lib/api/client.js';
	import ArtistTypeCycle from '#lib/components/artist-type-cycle.svelte';
	import Thumb from '#lib/components/thumb.svelte';
	import { session } from '#lib/utils/session.svelte.js';

	// A collective of the list: an artist of the library (the card opens its page), or one the library lost in a reset (it
	// keeps the stored name and cover and can only be taken off the list).
	let { card, onchange }: { card: CollectiveCard; onchange: () => void } = $props();

	let removing = $state(false);

	async function remove() {
		removing = true;
		const { error } = await api.DELETE('/api/v1/collectives/{genius_id}', {
			params: { path: { genius_id: card.genius_id } }
		});
		removing = false;
		if (!error) onchange();
	}
</script>

<article class="relative flex flex-col gap-3 rounded-xl bg-card p-3 hover:bg-muted/60 sm:flex-row">
	{#if card.artist_id !== null}
		<a
			href={resolve('/artists/[id]', { id: String(card.artist_id) })}
			aria-label="Open {card.base_name}"
			class="absolute inset-0 rounded-xl"
		></a>
	{/if}

	{#if card.artist_id === null && session.canEdit}
		<button
			type="button"
			class="pointer-events-auto absolute top-2 right-2 z-10 rounded-md p-1 text-subtle hover:bg-muted hover:text-destructive disabled:opacity-50"
			aria-label="Remove {card.base_name} from the list"
			title="Remove from the list"
			disabled={removing}
			onclick={() => void remove()}
		>
			<X class="size-3.5" />
		</button>
	{/if}

	<Thumb
		src={card.cover_url}
		name={card.base_name}
		class="aspect-square h-auto w-full shrink-0 rounded-lg text-2xl sm:aspect-auto sm:size-14 sm:text-lg"
	/>

	<div class="pointer-events-none flex min-w-0 flex-1 flex-col">
		<h3
			class="truncate font-medium text-foreground {card.artist_id === null && session.canEdit
				? 'pr-6'
				: ''}"
		>
			{card.base_name}
		</h3>

		<div class="relative mt-2 flex items-center justify-between gap-2 text-xs sm:mt-auto">
			{#if card.artist_id !== null}
				{#if session.canEdit}
					<span class="pointer-events-auto">
						<ArtistTypeCycle artist={{ id: card.artist_id, artist_type: 'collective' }} />
					</span>
				{:else}
					<span class="text-foreground/50">Collective</span>
				{/if}
			{:else}
				<span class="text-subtle">Not in the library</span>
			{/if}
		</div>
	</div>
</article>
