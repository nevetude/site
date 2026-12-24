<script lang="ts">
	import Globe from '@lucide/svelte/icons/globe';
	import Music2 from '@lucide/svelte/icons/music-2';
	import {
		siApplemusic,
		siBandcamp,
		siFacebook,
		siInstagram,
		siShazam,
		siSnapchat,
		siSoundcloud,
		siSpotify,
		siTidal,
		siTelegram,
		siTiktok,
		siVk,
		siX,
		siYoutube
	} from 'simple-icons';
	import type { ArtistDetail } from '#lib/api/client.js';
	import ExtLink from '#lib/components/ext-link.svelte';

	let { links }: { links: ArtistDetail['links'] } = $props();

	// The brands that are in black (X, TikTok, Tidal) light up in white on this dark page; the rest in their own colour.
	const white = 'FFFFFF';
	type Brand = { label: string; path?: string; hex: string };
	const BRANDS: Record<string, Brand> = {
		spotify: { label: 'Spotify', ...siSpotify },
		apple_music: { label: 'Apple Music', ...siApplemusic },
		youtube: { label: 'YouTube', ...siYoutube },
		soundcloud: { label: 'SoundCloud', ...siSoundcloud },
		bandcamp: { label: 'Bandcamp', ...siBandcamp },
		tidal: { label: 'Tidal', path: siTidal.path, hex: white },
		shazam: { label: 'Shazam', ...siShazam },
		instagram: { label: 'Instagram', ...siInstagram },
		twitter: { label: 'X', path: siX.path, hex: white },
		facebook: { label: 'Facebook', ...siFacebook },
		tiktok: { label: 'TikTok', path: siTiktok.path, hex: white },
		snapchat: { label: 'Snapchat', ...siSnapchat },
		vk: { label: 'VK', ...siVk },
		telegram: { label: 'Telegram', ...siTelegram },
		// No brand mark of these two in the set: a plain icon in a colour of its own.
		amazon_music: { label: 'Amazon Music', hex: '25D1DA' },
		website: { label: 'Website', hex: white }
	};

	// The site has no name of its own: its address is the name (without "www.").
	const label = (kind: string, url: string) =>
		kind === 'website' ? new URL(url).host.replace(/^www\./, '') : BRANDS[kind].label;

	// Two rows: the pages of the artist on social networks (and its own site; VK and X are the last ones), and the
	// places where its music is heard or seen (YouTube is one of them).
	const SOCIAL = [
		'website',
		'instagram',
		'facebook',
		'tiktok',
		'snapchat',
		'telegram',
		'vk',
		'twitter'
	];

	// A mockup: these four are always in the social group, to see it with more rows than Genius gives.
	const MOCKED = [
		{ kind: 'vk', url: 'https://vk.ru/' },
		{ kind: 'telegram', url: 'https://telegram.org/' },
		{ kind: 'facebook', url: 'https://facebook.com/' },
		{ kind: 'twitter', url: 'https://x.com/' }
	];

	const all = $derived([
		...links,
		...MOCKED.filter((mock) => !links.some((link) => link.kind === mock.kind))
	]);
	const groups = $derived(
		[
			{
				title: 'Social',
				items: SOCIAL.flatMap((kind) => all.filter((link) => link.kind === kind))
			},
			{ title: 'Streaming', items: all.filter((link) => !SOCIAL.includes(link.kind)) }
		].filter((group) => group.items.length)
	);

	// The mark stays in its place and only takes its colour; the lighter circle around it grows a tail with the
	// name of the service, always three marks wide counting the hovered one, to the left at the end of its row.
	const SLOT = 31.5; // size-9
	const GAP = 3.5; // the gap-1 of the row
	const PAD = 3.5; // the p-1 of the row
	const SPAN = SLOT * 3 + GAP * 2; // the hovered mark and the two places beside it
	let hover = $state<{ row: number; i: number } | null>(null);
	let last = $state([0, 0]);
	let top = $state([0, 0]); // the mark over the chip: its own circle stays above the tail while it fades
	let geo = $state([
		{ dir: 'r', at: 0, w: SPAN },
		{ dir: 'r', at: 0, w: SPAN }
	]);

	function enter(row: number, i: number, el: HTMLElement) {
		last[row] = i;
		top[row] = i;
		const left = el.offsetLeft;
		const right = left + el.offsetWidth;
		const box = el.parentElement!;
		const roomR = box.clientWidth - PAD - left;
		const roomL = right - PAD;
		const dir = roomR >= SPAN ? 'r' : roomL >= SPAN ? 'l' : roomR >= roomL ? 'r' : 'l';
		geo[row] = {
			dir,
			at: dir === 'r' ? left : box.clientWidth - right,
			w: Math.min(SPAN, dir === 'r' ? roomR : roomL)
		};
		hover = { row, i };
	}

	function leave() {
		hover = null;
	}
</script>

<!-- The links of the artist as two rounded rows of marks, without a title and without names: under the pointer
     (or the keyboard focus) the mark takes the colour of its brand in its place, and a lighter tail with the name
     of the service slides out of the circle around it, over the two marks beside it. -->
{#if groups.length}
	<section aria-label="Links" class="flex flex-col items-start gap-2">
		{#each groups as group, row (group.title)}
			{@const svc = group.items[last[row]]}
			<div
				role="group"
				class="relative flex flex-wrap items-center gap-1 rounded-full bg-card p-1"
				onpointerleave={leave}
				onfocusout={(e) => {
					if (!e.currentTarget.contains(e.relatedTarget as Node)) leave();
				}}
			>
				{#each group.items as link, i (link.kind)}
					{@const brand = BRANDS[link.kind]}
					<ExtLink
						href={link.url}
						aria-label={label(link.kind, link.url)}
						title={label(link.kind, link.url)}
						style="--brand:#{brand.hex}"
						class="group relative flex size-9 items-center justify-center rounded-full text-subtle transition-colors duration-150 hover:bg-muted focus-visible:bg-muted {i ===
						top[row]
							? 'z-20'
							: 'z-0'}"
						onpointerenter={(e) => enter(row, i, e.currentTarget)}
						onfocus={(e) => enter(row, i, e.currentTarget)}
					>
						{#if brand.path}
							<svg
								viewBox="0 0 24 24"
								aria-hidden="true"
								class="size-4 shrink-0 fill-current text-subtle transition-colors duration-150 group-hover:text-(--brand) group-focus-visible:text-(--brand)"
								><path d={brand.path} /></svg
							>
						{:else if link.kind === 'website'}
							<Globe
								class="size-4 shrink-0 text-subtle transition-colors duration-150 group-hover:text-(--brand) group-focus-visible:text-(--brand)"
								aria-hidden="true"
							/>
						{:else}
							<Music2
								class="size-4 shrink-0 text-subtle transition-colors duration-150 group-hover:text-(--brand) group-focus-visible:text-(--brand)"
								aria-hidden="true"
							/>
						{/if}
					</ExtLink>
				{/each}
				<div
					class="chip pointer-events-none absolute inset-y-1 z-10 flex items-center rounded-full bg-muted text-foreground {geo[row]
						.dir === 'r'
						? 'from-r pl-[35px] pr-2'
						: 'from-l pr-[35px] pl-2'} {hover?.row === row ? 'open' : ''}"
					style:left={geo[row].dir === 'r' ? `${geo[row].at}px` : 'auto'}
					style:right={geo[row].dir === 'l' ? `${geo[row].at}px` : 'auto'}
					style:width="{geo[row].w}px"
					aria-hidden="true"
				>
					<span
						class="block w-full min-w-0 truncate text-xs font-semibold {geo[row].dir === 'l'
							? 'text-right'
							: ''}">{label(svc.kind, svc.url)}</span
					>
				</div>
			</div>
		{/each}
	</section>
{/if}

<style>
	.chip {
		opacity: 0;
		transition:
			clip-path 0.25s cubic-bezier(0.22, 1, 0.36, 1),
			left 0.25s cubic-bezier(0.22, 1, 0.36, 1),
			right 0.25s cubic-bezier(0.22, 1, 0.36, 1),
			opacity 0.15s ease 0.12s;
	}
	.chip.from-r {
		clip-path: inset(0 calc(100% - 31.5px) 0 0 round 999px);
	}
	.chip.from-l {
		clip-path: inset(0 0 0 calc(100% - 31.5px) round 999px);
	}
	.chip.open {
		clip-path: inset(0 0 0 0 round 999px);
		opacity: 1;
		transition:
			clip-path 0.25s cubic-bezier(0.22, 1, 0.36, 1),
			left 0.25s cubic-bezier(0.22, 1, 0.36, 1),
			right 0.25s cubic-bezier(0.22, 1, 0.36, 1),
			opacity 0.12s ease;
	}
	@media (prefers-reduced-motion: reduce) {
		.chip,
		.chip.open {
			transition: none;
		}
	}
</style>