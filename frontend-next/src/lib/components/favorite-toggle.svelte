<script lang="ts">
	import Star from '@lucide/svelte/icons/star';
	import { Button } from '#lib/components/ui/button/index.js';
	import { favorites } from '#lib/utils/favorites.svelte.js';
	import { session } from '#lib/utils/session.svelte.js';

	// A star on a card of an artist or a group. Only an editor sees it: the server still decides who may write.
	// `auto`: the artist is a collective, and the list of collectives is its own favorite, so the star is filled and
	// does not take a press.
	let {
		geniusId,
		name,
		auto = false,
		class: className = ''
	}: { geniusId: number | null; name: string; auto?: boolean; class?: string } = $props();

	const marked = $derived(auto || favorites.has(geniusId));
</script>

{#if session.canEdit && geniusId !== null}
	{#if auto}
		<span
			class="relative z-10 flex size-7 items-center justify-center text-subtle {className}"
			role="img"
			aria-label="{name} is in Collectives"
			title="In Collectives"
		>
			<Star class="size-4 fill-current" aria-hidden="true" />
		</span>
	{:else}
		<Button
			variant="ghost"
			size="icon"
			class="relative z-10 size-7 text-subtle hover:text-foreground {className}"
			aria-pressed={marked}
			aria-label="{marked ? 'Remove' : 'Add'} {name} {marked ? 'from' : 'to'} favorites"
			title={marked ? 'Remove from favorites' : 'Add to favorites'}
			disabled={favorites.busy.includes(geniusId)}
			onclick={(event) => {
				event.stopPropagation();
				void favorites.toggle(geniusId);
			}}
		>
			<Star class="size-4 {marked ? 'fill-current' : ''}" aria-hidden="true" />
		</Button>
	{/if}
{/if}
