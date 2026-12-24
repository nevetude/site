<script lang="ts">
	import type { Snippet } from 'svelte';
	import { fade } from 'svelte/transition';
	import ExtLink from '#lib/components/ext-link.svelte';

	// The head of a detail page: the title (one line, cut with "…" when long; the whole of it is in the tooltip) with
	// what goes after it (`after`: the variant, a mark), and under it a line of artists (`children`). The title leads to
	// the entity on Genius for now. `state`: a badge of the state of the entity, beside the title and never cut by it.
	// `edit`: the fields of the title in the edit mode, in the place of the title; `editChildren`: the line under it in
	// the edit mode, in the place of `children`. Both stand in one cell of a grid, so a swap of the two fades and the
	// lines under the head do not move. `wrap`: `children` may take several lines (the caller clamps them) instead of
	// one line cut with "…".
	type Props = {
		title: string;
		tooltip?: string;
		genius?: string | null;
		after?: Snippet;
		state?: Snippet;
		edit?: Snippet;
		editChildren?: Snippet;
		children?: Snippet;
		wrap?: boolean;
	};

	let {
		title,
		tooltip = title,
		genius,
		after,
		state,
		edit,
		editChildren,
		children,
		wrap = false
	}: Props = $props();
</script>

<div class="space-y-2">
	<div class="flex min-w-0 items-center gap-2">
		<div class="grid min-w-0 flex-1">
			{#if edit}
				<div
					class="col-start-1 row-start-1 min-w-0 space-y-1.5"
					transition:fade|local={{ duration: 150 }}
				>
					{@render edit()}
				</div>
			{:else}
				<h1
					title={tooltip}
					class="col-start-1 row-start-1 min-w-0 truncate text-[1.2rem] leading-tight font-bold"
					transition:fade|local={{ duration: 150 }}
				>
					{#if genius}
						<ExtLink href={genius} title="Open on Genius">{title}</ExtLink>
					{:else}{title}{/if}
					{@render after?.()}
				</h1>
			{/if}
		</div>
		{@render state?.()}
	</div>
	{#if editChildren}
		<div class="grid min-w-0">
			{#if edit}
				<div class="col-start-1 row-start-1 min-w-0" transition:fade|local={{ duration: 150 }}>
					{@render editChildren()}
				</div>
			{:else}
				<p
					class="col-start-1 row-start-1 truncate text-lg font-medium empty:hidden"
					transition:fade|local={{ duration: 150 }}
				>
					{@render children?.()}
				</p>
			{/if}
		</div>
	{:else if wrap}
		<div class="text-lg font-medium empty:hidden">{@render children?.()}</div>
	{:else}
		<p class="truncate text-lg font-medium empty:hidden">{@render children?.()}</p>
	{/if}
</div>
