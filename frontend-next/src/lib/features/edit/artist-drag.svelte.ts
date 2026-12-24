import { tick } from 'svelte';

const THRESHOLD = 5; // px the pointer must go before a press is a drag
const FLIGHT = 260; // ms the chip in the hand takes to fly to its place
const FLIGHT_EASING = 'cubic-bezier(0.22, 1, 0.36, 1)';

export type DraftArtist = { id: number; base_name: string };
export type ArtistList = 'artists' | 'featured';

/**
 * An artist taken with the pointer and carried over the two lists of a song (edit mode), as a release is carried over
 * the categories of an artist: the chip is copied and the copy follows the pointer (lifted, a little tilted, with a
 * shadow), the original stays dimmed in its place. The list under the pointer (`data-artists`) shows a caret where the
 * artist would go, in the line the pointer is on. On release `onmove` is called, the chip flies to the place it takes
 * and shows when it has landed; anywhere else it flies back. Escape lets go of the chip.
 */
export class ArtistDrag {
	/** The artist in the hand. */
	artist = $state<DraftArtist | null>(null);
	from = $state<ArtistList>('artists');
	/** The list under the pointer and the place in it, before the chip at `index`; null over neither list. */
	over = $state<{ list: ArtistList; index: number } | null>(null);
	/** The place (`list|artist`) a chip is flying to: its chip there stays hidden until it has landed. */
	landing = $state<string | null>(null);

	private pressed: {
		artist: DraftArtist;
		from: ArtistList;
		index: number;
		chip: HTMLElement;
		rect: DOMRect;
		x: number;
		y: number;
	} | null = null;
	private ghost: HTMLElement | null = null;
	private pointer = { x: 0, y: 0 };

	/** `onmove` gets the place the artist takes in its new list, counted without it. */
	constructor(
		private readonly onmove: (
			artist: DraftArtist,
			from: ArtistList,
			to: ArtistList,
			index: number
		) => void
	) {}

	press(
		event: PointerEvent,
		artist: DraftArtist,
		from: ArtistList,
		index: number,
		chip: HTMLElement
	) {
		if (event.button !== 0 || this.pressed || this.artist) return;
		this.pressed = {
			artist,
			from,
			index,
			chip,
			rect: chip.getBoundingClientRect(),
			x: event.clientX,
			y: event.clientY
		};
		this.pointer = { x: event.clientX, y: event.clientY };
		window.addEventListener('pointermove', this.move);
		window.addEventListener('pointerup', this.release);
		window.addEventListener('pointercancel', this.release);
		// Captured, so that Escape lets go of the chip and does not also cancel the edit mode of the page.
		window.addEventListener('keydown', this.key, true);
	}

	destroy() {
		this.unlisten();
		this.ghost?.remove();
		document.documentElement.classList.remove('dragging');
	}

	private unlisten() {
		window.removeEventListener('pointermove', this.move);
		window.removeEventListener('pointerup', this.release);
		window.removeEventListener('pointercancel', this.release);
		window.removeEventListener('keydown', this.key, true);
	}

	private move = (event: PointerEvent) => {
		this.pointer = { x: event.clientX, y: event.clientY };
		const press = this.pressed;
		if (!press) return;
		if (!this.ghost) {
			if (Math.hypot(event.clientX - press.x, event.clientY - press.y) < THRESHOLD) return;
			this.lift(press);
		}
		this.follow();
		this.seek();
	};

	private lift(press: NonNullable<ArtistDrag['pressed']>) {
		const ghost = press.chip.cloneNode(true) as HTMLElement;
		ghost.removeAttribute('data-artist');
		Object.assign(ghost.style, {
			position: 'fixed',
			left: `${press.rect.left}px`,
			top: `${press.rect.top}px`,
			width: `${press.rect.width}px`,
			height: `${press.rect.height}px`,
			margin: '0',
			zIndex: '60',
			pointerEvents: 'none',
			opacity: '1',
			willChange: 'transform',
			// scale and rotate are properties of their own: they ease while `transform` follows the pointer at once
			transition: 'scale 180ms ease-out, rotate 180ms ease-out, box-shadow 180ms ease-out',
			boxShadow: '0 0 0 rgba(0,0,0,0)'
		});
		document.body.append(ghost);
		this.ghost = ghost;
		this.artist = press.artist;
		this.from = press.from;
		document.documentElement.classList.add('dragging');
		requestAnimationFrame(() => {
			ghost.style.scale = '1.05';
			ghost.style.rotate = '2deg';
			ghost.style.boxShadow = '0 18px 36px rgba(0, 0, 0, 0.5)';
		});
	}

	private follow() {
		const press = this.pressed;
		if (!press || !this.ghost) return;
		this.ghost.style.transform = `translate(${this.pointer.x - press.x}px, ${this.pointer.y - press.y}px)`;
	}

	/** The group of the list under the pointer, if any. */
	private under(): HTMLElement | null {
		return (
			document
				.elementFromPoint(this.pointer.x, this.pointer.y)
				?.closest<HTMLElement>('[data-artists]') ?? null
		);
	}

	private seek() {
		const group = this.under();
		if (!group) {
			this.over = null;
			return;
		}
		const list = group.dataset.artists as ArtistList;
		// The place is before the first chip of the line the pointer is on whose middle is past the pointer; below the
		// last line it is the end.
		const { x, y } = this.pointer;
		let index = 0;
		for (const chip of group.querySelectorAll<HTMLElement>('[data-artist]')) {
			const box = chip.getBoundingClientRect();
			if (y < box.top) break; // the pointer is above the line of this chip
			if (y > box.bottom || x > box.left + box.width / 2)
				index++; // this chip is before the pointer
			else break;
		}
		if (this.over?.list !== list || this.over.index !== index) this.over = { list, index };
	}

	private key = (event: KeyboardEvent) => {
		if (event.key === 'Escape' && this.ghost) {
			event.stopPropagation();
			this.over = null;
			void this.drop();
		}
	};

	private release = () => {
		if (!this.ghost) {
			this.unlisten(); // a press that did not move
			this.pressed = null;
			return;
		}
		void this.drop();
	};

	private async drop() {
		const press = this.pressed;
		const ghost = this.ghost;
		if (!press || !ghost) return;
		this.unlisten();
		const over = this.over;
		this.over = null;
		let place = press.from;
		if (over) {
			// The place was counted with the chip in its old list: in the same list it is one less after the chip goes.
			const index =
				over.list === press.from
					? over.index > press.index
						? over.index - 1
						: over.index
					: over.index;
			if (over.list !== press.from || index !== press.index) {
				this.onmove(press.artist, press.from, over.list, index);
				place = over.list;
				this.landing = `${over.list}|${press.artist.id}`; // its chip in the new place waits for the flight
				await tick();
			}
		}
		await this.fly(ghost, press, place);
		ghost.remove();
		this.landing = null;
		this.artist = null;
		this.over = null;
		this.ghost = null;
		this.pressed = null;
		document.documentElement.classList.remove('dragging');
	}

	/** The chip in the hand goes to the chip that is in the page now (its new place, or the old one). */
	private async fly(
		ghost: HTMLElement,
		press: NonNullable<ArtistDrag['pressed']>,
		place: ArtistList
	) {
		const chip = document.querySelector<HTMLElement>(
			`[data-artists="${place}"] [data-artist="${press.artist.id}"]`
		);
		ghost.style.scale = '1';
		ghost.style.rotate = '0deg';
		ghost.style.boxShadow = '0 0 0 rgba(0, 0, 0, 0)';
		if (!chip) {
			await ghost.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 160, fill: 'forwards' })
				.finished;
			return;
		}
		chip.scrollIntoView({ block: 'nearest', inline: 'nearest' });
		const to = chip.getBoundingClientRect();
		await ghost.animate(
			[
				{ transform: ghost.style.transform || 'translate(0, 0)' },
				{ transform: `translate(${to.left - press.rect.left}px, ${to.top - press.rect.top}px)` }
			],
			{ duration: FLIGHT, easing: FLIGHT_EASING, fill: 'forwards' }
		).finished;
	}
}
