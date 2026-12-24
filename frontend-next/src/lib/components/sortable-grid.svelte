<script lang="ts" generics="T">
	import type { Snippet } from 'svelte';
	import { cn } from '#lib/utils/cn.js';

	// A grid of cards that an editor can put in another place by dragging one onto another. The card in the hand is
	// dimmed; a drop calls `onreorder` with the new order, and the parent saves it and puts the old order back on error.
	type Props = {
		items: T[];
		key: (item: T) => number;
		onreorder: (next: T[]) => Promise<void>;
		empty?: string;
		disabled?: boolean;
		children: Snippet<[T]>;
	};

	let { items, key, onreorder, empty, disabled = false, children }: Props = $props();

	let dragging = $state<number | null>(null);
	let saving = $state(false);

	async function drop(target: number) {
		const from = dragging;
		dragging = null;
		if (disabled || from === null || from === target) return;
		const next = [...items];
		const [moved] = next.splice(from, 1);
		if (!moved) return;
		next.splice(target, 0, moved);
		saving = true;
		try {
			await onreorder(next);
		} finally {
			saving = false;
		}
	}
</script>

{#if empty && items.length === 0}
	<p class="rounded-xl bg-card p-6 text-center text-sm text-subtle">{empty}</p>
{:else}
	<div
		role="list"
		class={cn(
			'grid grid-cols-2 gap-3 sm:grid-cols-[repeat(auto-fill,minmax(14.875rem,1fr))]',
			saving && 'pointer-events-none'
		)}
	>
		{#each items as item, index (key(item))}
			<div
				role="listitem"
				class={cn('rounded-xl', dragging === index && 'opacity-40')}
				draggable={!disabled}
				ondragstart={() => (dragging = index)}
				ondragend={() => (dragging = null)}
				ondragover={(event) => {
					if (disabled || dragging === null) return;
					event.preventDefault();
				}}
				ondrop={(event) => {
					event.preventDefault();
					void drop(index);
				}}
			>
				{@render children(item)}
			</div>
		{/each}
	</div>
{/if}
