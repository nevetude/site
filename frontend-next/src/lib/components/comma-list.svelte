<script lang="ts">
	// Names in running text: grey commas, and a name never breaks across two lines (the line may break after a
	// comma). `wrap` false: the list stays on one line (its parent cuts it with "…"), no break after a comma.
	// `tinted[i]`: the place of the name among the artists of the album, so it gets the colour of that place
	// (`--artist-color-N`, or `--artist-color` where places are not set); inside a link that is hovered it goes
	// white with the rest (`[data-tint]` in `app.css`).
	let {
		items,
		wrap = true,
		tinted
	}: { items: string[]; wrap?: boolean; tinted?: (number | undefined)[] } = $props();
</script>

{#each items as item, i (i)}{#if i}<span class="mr-[0.3em] text-subtle">,</span>{#if wrap}<wbr
			/>{/if}{/if}<span
		class="whitespace-nowrap {tinted?.[i] ? 'text-(--name-tint)' : ''}"
		style:--name-tint={tinted?.[i]
			? `var(--artist-color-${tinted[i]},var(--artist-color))`
			: undefined}
		data-tint={tinted?.[i] ? '' : undefined}>{item}</span
	>{/each}
