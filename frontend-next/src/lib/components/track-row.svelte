<script lang="ts">
	import type { Snippet } from 'svelte';
	import EllipsisVertical from '@lucide/svelte/icons/ellipsis-vertical';
	import Plus from '@lucide/svelte/icons/plus';
	import CommaList from '#lib/components/comma-list.svelte';
	import ExplicitMark from '#lib/components/explicit-mark.svelte';
	import ExtLink from '#lib/components/ext-link.svelte';
	import Thumb from '#lib/components/thumb.svelte';
	import { cn } from '#lib/utils/cn.js';
	import { formatCount } from '#lib/utils/format.js';

	// One song in a list, a link to its page: its picture, the title with what stands after it (`inline`: the
	// featured artists), a second line (`sub`: the album, the artists), the producers and the views at the
	// right end. `lead` is a column before the picture (the number on an album). Everything written stands on one line:
	// what does not fit is cut with "…". Every row is 40px high, with or without a second line: two lines fit in it,
	// so a row never grows. The producers, the mark and the views stand on the baseline of the title, not on
	// the middle of the whole row: a second line under the title must not push them down. The producers take
	// the width left after the title and give it back when the title needs it: the title is never cut for them.
	// Under the pointer (or the keyboard) the number gives its place to an add button and the views to a more
	// button: they stand over the row, outside the link, so a press on them never opens the song. They answer
	// with light and a press of their own, and do nothing else yet.
	// `extHref` is the Genius page of a stub song: its name leads there, while the rest of the row (a link
	// stretched over it, under the name) still opens the page of the song here. `dim` is a stub whose name is
	// dimmed: the state is not marked with a word beside it but with the name itself standing apart.
	type Props = {
		href: string;
		extHref?: string | null;
		thumb: string | null;
		title: string;
		variant?: string | null;
		dim?: boolean;
		lead?: Snippet;
		inline?: Snippet;
		sub?: Snippet;
		producers?: { names: string[]; tinted?: (number | undefined)[] };
		views?: number | null;
		viewsTitle?: string;
		explicit?: boolean;
		class?: string;
	};

	let {
		href,
		extHref,
		thumb,
		title,
		variant,
		dim = false,
		lead,
		inline,
		sub,
		producers,
		views,
		viewsTitle,
		explicit = false,
		class: className
	}: Props = $props();

	// The two hover buttons: the whole height of the row is the press zone, but nothing of the button itself is
	// drawn — only the glyph lights up and grows a little under the pointer, and answers to a press.
	const ACTION =
		'group/action absolute inset-y-0 z-20 flex cursor-pointer items-center justify-center opacity-0 transition-opacity duration-150 group-focus-within:opacity-100 group-hover:opacity-100';
	// The glyph grows from its own centre (`origin-center`): the box it stands in never moves, so the cross or the
	// dots stay put while they swell under the pointer, and shrink into the press.
	const GLYPH =
		'flex size-[20px] origin-center items-center justify-center text-muted-foreground transition duration-150 group-hover/action:scale-125 group-hover/action:text-foreground group-active/action:scale-90';
	const FADE = 'transition-opacity duration-150 group-focus-within:opacity-0 group-hover:opacity-0';
</script>

{#snippet name()}
	{title}{#if variant}<span class="ml-1.5 text-muted-foreground">{variant}</span>{/if}
{/snippet}

<!-- The address is made by the page that knows the route (the lint rule cannot see that through a prop). -->
<!-- eslint-disable svelte/no-navigation-without-resolve -->
<div class="group relative">
	<svelte:element
		this={extHref ? 'div' : 'a'}
		href={extHref ? undefined : href}
		class={cn(
			'grid h-[43px] items-center gap-2 rounded-lg px-[12px] hover:bg-black/20',
			// The lead (the number on an album) is the whole 28px from the edge to the picture, with no gap after it.
			lead
				? 'grid-cols-[28px_1.75rem_minmax(0,1fr)] gap-x-0 pl-0'
				: 'grid-cols-[1.75rem_minmax(0,1fr)]',
			className
		)}
	>
		{#if extHref}
			<!-- The row itself: it stands over everything but the name and the hover buttons. -->
			<a {href} aria-label={title} class="absolute inset-0 z-10"></a>
		{/if}
		{#if lead}
			<span class="flex items-center justify-center {FADE}">{@render lead()}</span>
		{/if}
		<Thumb src={thumb} name="" class="size-8 rounded-md" />
		<div class={cn('flex min-w-0 items-baseline gap-2', lead && 'pl-2')}>
			<div class="flex min-w-0 flex-col">
				<div class="flex min-w-0 items-baseline gap-1.5">
					{#if extHref}
						<ExtLink
							href={extHref}
							class="relative z-20 truncate text-sm leading-snug {dim
								? 'text-muted-foreground'
								: ''}"
						>
							{@render name()}
						</ExtLink>
					{:else}
						<span class="truncate text-sm leading-snug {dim ? 'text-muted-foreground' : ''}"
							>{@render name()}</span
						>
					{/if}
					{@render inline?.()}
				</div>
				{#if sub}
					<div class="mt-0.5 truncate text-xs leading-snug text-muted-foreground empty:hidden">
						{@render sub()}
					</div>
				{/if}
			</div>
			{#if producers?.names.length}
				<span
					class="min-w-0 flex-1 truncate text-right text-[12px] leading-snug text-muted-foreground"
					title={producers.names.join(', ')}
				>
					<CommaList items={producers.names} wrap={false} tinted={producers.tinted} />
				</span>
			{/if}
			{#if views !== undefined || explicit}
				<span class="ml-auto flex shrink-0 flex-row-reverse items-center gap-1">
					<!-- At least 14px, with or without a count: a short count keeps the mark before it in place, a long one moves it. -->
					<span
						class="min-w-[14px] text-right text-[10px] text-muted-foreground tabular-nums {FADE}"
						title={viewsTitle}
					>
						{views ? formatCount(views) : ''}
					</span>
					{#if explicit}<ExplicitMark class="size-[10px] text-muted-foreground" />{/if}
				</span>
			{/if}
		</div>
	</svelte:element>
	{#if lead}
		<button type="button" aria-label="Add" title="Add" class="{ACTION} left-0 w-[28px]">
			<span class={GLYPH}><Plus strokeWidth={2.5} class="size-3.5" /></span>
		</button>
	{/if}
	{#if views !== undefined || explicit}
		<button
			type="button"
			aria-label="More actions"
			title="More"
			class="{ACTION} right-[9px] w-[20px]"
		>
			<span class={GLYPH}><EllipsisVertical strokeWidth={2.5} class="size-4" /></span>
		</button>
	{/if}
</div>
