<script lang="ts">
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import X from '@lucide/svelte/icons/x';
	import { tick, untrack, type Snippet } from 'svelte';
	import { snapshot } from '$app/navigation';
	import { flip } from 'svelte/animate';
	import { resolve } from '$app/paths';
	import type { ArtistAlbum } from '#lib/api/client.js';
	import AlbumCard from '#lib/features/album/album-card.svelte';
	import type { ReleaseDrag } from '#lib/features/artist/release-drag.svelte.js';
	import { watchWidth } from '#lib/utils/watch-size.js';
	import { cardSpan, cardHeight, cellsPerRow, coverSize, perRow } from '#lib/utils/albums.js';

	type Props = {
		snapshotId?: string; // stable per artist, block and category; reading mode only
		title?: string; // none: only the controls of the strip
		albums: ArtistAlbum[];
		headerActions?: Snippet;
		songs?: boolean; // the cards are songs (the Singles category): they lead to the page of the song
		view: 'grid' | 'list';
		openAll: boolean; // every category follows this; a click on the title still opens just one
		startOpen?: boolean; // open from the start, as if the chevron was pressed; it can still be closed
		resetKey: string; // a new key (another order or role) starts the strip from its beginning
		columns?: number; // cards per row of the grid view, when the place decides it and not the width
		note?: string; // a third line on every card of the grid view
		showViews?: boolean; // the views of the album on its card, in the place of the date (the list is sorted by them)
		markUnreleased?: boolean; // the cards show the sign of an album that is not out yet
		scrollEnd?: number; // a new number scrolls the strip to its end, if it has an album that is not out yet
		type?: string; // the kind of release the category is, for the edit mode: a card is dropped on it
		remove?: (album: ArtistAlbum) => void; // the edit mode of a series: a cross on every card takes it out
		drag?: ReleaseDrag | null; // the edit mode: the cards are taken and carried, and an empty place stands first
	};

	let {
		snapshotId,
		title,
		albums,
		headerActions,
		songs = false,
		view,
		openAll,
		startOpen = false,
		resetKey,
		columns,
		note,
		showViews = false,
		type,
		scrollEnd = 0,
		markUnreleased = false,
		remove,
		drag = null
	}: Props = $props();

	let expanded = $derived(startOpen || openAll);
	let scroller = $state<HTMLElement | null>(null);
	let track = $state<HTMLElement | null>(null);
	let width = $state(0); // the width of the strip, which is the same open or closed
	let offset = $state(0); // how far the strip is scrolled, in percent of its length
	let more = $state(false); // there are albums past the right edge, so the last card fades
	let scrub = $state(false); // the bar is held, so the hand stays closed even outside the bar
	let restoring = false;
	// The strip is drawn before its width is known, and its cards stand at the height of a width of zero until the
	// width arrives: that first height must not be eased, or the block unfolds on every mount. Only a change after
	// the strip has stood at its real height (a switch between the views) is animated.
	let settled = $state(false);

	const id = untrack(() => snapshotId);
	if (id !== undefined) {
		snapshot({
			id,
			capture: () => ({
				expanded,
				scrollLeft: scroller?.scrollLeft ?? 0,
				width,
				viewportWidth: window.innerWidth
			}),
			restore: (saved) => {
				restoring = true;
				width = saved.viewportWidth === window.innerWidth ? saved.width : 0;
				void expanded;
				expanded = saved.expanded;
				void tick().then(async () => {
					// The parent also restores openAll. Read its now-current derived value before
					// overriding it, so a lazy recomputation cannot erase this category's choice.
					void expanded;
					expanded = saved.expanded;
					if (!width && scroller) width = scroller.clientWidth;
					await tick();
					if (scroller) scroller.scrollLeft = saved.scrollLeft;
					onscroll();
					restoring = false;
				});
			}
		});
	}

	// Closed, the strip is one row that scrolls sideways; open, the same cards wrap into rows. Both take
	// the number of cards per row and the gap from the same place, so opening never resizes a card.
	const cells = $derived(columns ?? cellsPerRow(width));
	const perView = $derived(perRow(width, view, cells));
	// A card is `span` cells wide; the cell is a share of the row.
	const cardWidth = $derived(`calc(${cardSpan(width, view, cells) * 100}% / ${cells})`);
	// Everything fits in one row: there is nothing to scroll and nothing more to open.
	const fits = $derived(albums.length <= perView);
	// A release is being carried and this category would take it.
	const receiving = $derived(!!drag && drag.over === type && drag.from !== type);
	const height = $derived(cardHeight(width, view, cells, !!note));
	const scrolls = $derived(!expanded && !fits);

	// A frame after the width has arrived the real height has been drawn: from then on a change of it is eased.
	$effect(() => {
		if (settled || !width) return;
		const frame = requestAnimationFrame(() => (settled = true));
		return () => cancelAnimationFrame(frame);
	});

	// The width is read as soon as the strip is in the page, before the first paint: the cards take their real
	// height at once, and nothing below them moves while the block is drawn. `watchWidth` only follows later changes.
	$effect(() => {
		if (scroller) width = scroller.clientWidth;
	});

	// A new order starts the strip from its beginning. Without this the browser keeps the album that was
	// first in view in sight and carries the strip along with it. Showing or hiding the unreleased
	// albums is not a new order: the strip stays where it was.
	$effect(() => {
		void resetKey;
		if (scroller && !restoring) scroller.scrollLeft = 0;
	});

	let seenEnd: number | undefined; // the number the first time it is read is not a request
	$effect(() => {
		const previous = seenEnd;
		seenEnd = scrollEnd;
		if (previous === undefined || previous === scrollEnd) return;
		if (!albums.some((album) => album.is_released === false)) return;
		void tick().then(() => scroller?.scrollTo({ left: scroller.scrollWidth, behavior: 'smooth' }));
	});

	const onscroll = () => {
		if (!scroller) return;
		offset = (scroller.scrollLeft / scroller.scrollWidth) * 100;
		more = scroller.scrollLeft + scroller.clientWidth < scroller.scrollWidth - 1;
	};
	// The albums, the width or the view can change the end of the strip without a scroll.
	$effect(() => {
		void [width, albums, expanded, view];
		void tick().then(onscroll);
	});
	const scrollBy = (direction: 1 | -1) =>
		scroller?.scrollBy({ left: direction * scroller.clientWidth });

	// The wheel over the strip, or over the bar above it, moves the albums sideways, and the page stays
	// where it is even at the ends.
	function wheel(node: HTMLElement) {
		const onWheel = (event: WheelEvent) => {
			if (!scrolls || !scroller) return;
			event.preventDefault();
			scroller.scrollLeft += event.deltaY + event.deltaX;
		};
		node.addEventListener('wheel', onWheel, { passive: false });
		return { destroy: () => node.removeEventListener('wheel', onWheel) };
	}

	// A click on the track, or a drag along it, puts the middle of the visible part where the pointer is.
	function seek(event: PointerEvent) {
		if (!scroller || !track) return;
		const box = track.getBoundingClientRect();
		const fraction = (event.clientX - box.left) / box.width;
		scroller.scrollLeft = fraction * scroller.scrollWidth - scroller.clientWidth / 2;
	}

	function grab(event: PointerEvent) {
		scrub = true;
		(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
		seek(event);
	}

	const ARROW =
		'flex size-6 shrink-0 items-center justify-center rounded-md text-muted-foreground hover:bg-accent hover:text-foreground';
</script>

<!-- In the edit mode the category takes a card that is dropped on it: the strip of its releases lights up while one is over
     it; a category with no releases keeps an empty strip, so it stays a block and takes a drop too. -->
<section class="group/category space-y-1" data-category={drag ? type : undefined}>
	<!-- Without a title the header is only the controls of the strip: nothing to show while everything fits. -->
	<header class="flex items-center gap-3 pl-3" class:hidden={!title && !scrolls}>
		{#if fits}
			<h3
				class="flex h-6 min-w-0 items-center truncate text-sm font-medium text-foreground"
				title="{albums.length} {songs ? 'songs' : 'releases'}"
			>
				{title}
			</h3>
		{:else}
			<!-- The name opens and closes the category; the tooltip says how many releases are in it. -->
			<button
				type="button"
				aria-expanded={expanded}
				title="{expanded ? 'Hide' : 'Show'} {albums.length}"
				class="group/title flex h-6 min-w-0 items-center gap-1.5 pr-2 text-foreground hover:text-white"
				onclick={() => (expanded = !expanded)}
			>
				<h3 class="truncate text-sm font-medium">{title}</h3>
				<!-- The chevron lights up with the name: the pointer on either of them is the pointer on the button. -->
				{#if expanded}<ChevronDown
						strokeWidth={3}
						class="size-3.5 text-muted-foreground group-hover/title:text-white"
					/>{:else}<ChevronRight
						strokeWidth={3}
						class="size-3.5 text-muted-foreground group-hover/title:text-white"
					/>{/if}
			</button>
		{/if}

		{#if scrolls}
			<!-- Beside the name, invisible until the pointer is over the category: the position, then the arrows.
			     The whole height of the position is a zone of its own: a click puts the strip there, the wheel moves it. -->
			<div
				class="flex min-w-0 flex-1 items-center opacity-0 group-hover/category:opacity-100 focus-within:opacity-100"
			>
				<!-- svelte-ignore a11y_no_static_element_interactions -->
				<div
					bind:this={track}
					use:wheel
					class="flex h-6 min-w-0 flex-1 items-center {scrub ? 'cursor-grabbing' : 'cursor-grab'}"
					onpointerdown={grab}
					onpointermove={(event) => event.buttons === 1 && seek(event)}
					onpointerup={() => (scrub = false)}
					onpointercancel={() => (scrub = false)}
				>
					<div class="relative h-2 w-full rounded-full bg-accent">
						<div
							class="absolute inset-y-0 rounded-full bg-foreground/40"
							style:left="{offset}%"
							style:width="{(perView / albums.length) * 100}%"
						></div>
					</div>
				</div>
				<!-- A gap from the bar, so a click that misses the arrow does not land on the bar. -->
				<div class="ml-3 flex shrink-0 items-center">
					<button type="button" class={ARROW} aria-label="Scroll left" onclick={() => scrollBy(-1)}>
						<ChevronLeft strokeWidth={3} class="size-3.5" />
					</button>
					<button type="button" class={ARROW} aria-label="Scroll right" onclick={() => scrollBy(1)}>
						<ChevronRight strokeWidth={3} class="size-3.5" />
					</button>
				</div>
			</div>
		{/if}
		{@render headerActions?.()}
	</header>

	{#if albums.length || !drag}
		<div
			bind:this={scroller}
			use:watchWidth={(w) => (width = w)}
			use:wheel
			{onscroll}
			class="grid rounded-xl transition-colors duration-200 [overflow-anchor:none] {receiving
				? 'bg-foreground/10'
				: ''} {scrolls && more ? 'fade-right' : ''} {expanded
				? ''
				: 'grid-flow-col overflow-x-auto overscroll-x-contain [scrollbar-width:none]'}"
			style:grid-template-columns={expanded ? `repeat(${perView}, ${cardWidth})` : undefined}
			style:grid-auto-columns={expanded ? undefined : cardWidth}
		>
			{#each albums as album (album.id)}
				<!-- The box moves when the cards around it come and go (`flip`); in the edit mode it is taken with a press. -->
				<!-- svelte-ignore a11y_no_static_element_interactions -->
				<div
					animate:flip={{ duration: 260 }}
					data-album={drag ? album.id : undefined}
					class="group/pick relative min-w-0 transition-opacity duration-200 {drag
						? 'cursor-grab touch-none select-none'
						: ''} {drag?.landing === `${type}|${album.id}`
						? 'opacity-0'
						: drag?.album?.id === album.id && drag.from === type
							? 'opacity-30'
							: ''}"
					ondragstart={drag ? (event) => event.preventDefault() : undefined}
					onpointerdown={drag && type
						? (event) => drag.press(event, album, type, event.currentTarget)
						: undefined}
				>
					<AlbumCard
						{album}
						href={songs ? resolve('/songs/[id]', { id: String(album.id) }) : undefined}
						{songs}
						layout={view}
						{height}
						animate={settled}
						{note}
						{showViews}
						editing={!!drag}
						{markUnreleased}
						cover={coverSize(width, cells)}
					/>
					{#if remove}
						<button
							type="button"
							aria-label="Take out of the series"
							title="Take out of the series"
							class="absolute top-4 right-4 flex size-6 items-center justify-center rounded-md bg-background/80 text-muted-foreground opacity-0 group-hover/pick:opacity-100 hover:bg-destructive/20 hover:text-destructive focus-visible:opacity-100"
							onpointerdown={(event) => event.stopPropagation()}
							onclick={() => remove(album)}
						>
							<X class="size-4" />
						</button>
					{/if}
				</div>
			{/each}
		</div>
	{:else}
		<!-- In the edit mode an empty category keeps the place of its strip: the block does not vanish when its last
		     release leaves, and the place takes a drop like any other. -->
		<div
			aria-hidden="true"
			class="h-14 rounded-xl border border-dashed border-foreground/15 transition-colors duration-200 {receiving
				? 'bg-foreground/10'
				: ''}"
		></div>
	{/if}
</section>

<style>
	/* A strip with more albums to the right: the last card fades into the panel, strongly enough that the year of
	   the card cut by the edge is not read. */
	.fade-right {
		mask-image: linear-gradient(to right, #000 calc(100% - 6rem), transparent calc(100% - 1.5rem));
	}
</style>
