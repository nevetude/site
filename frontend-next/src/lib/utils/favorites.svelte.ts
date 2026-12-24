import { api, type FavoriteCard } from '#lib/api/client.js';

/** The artists and groups marked by hand. The server owns the lists; this only mirrors them for every page. */
class Favorites {
	items = $state<FavoriteCard[]>([]);
	busy = $state<number[]>([]);

	has(geniusId: number | null): boolean {
		return geniusId !== null && this.items.some((item) => item.genius_id === geniusId);
	}

	async load() {
		const { data, error } = await api.GET('/api/v1/favorites');
		// An e2e mock answers every unknown GET with a page object; a list of favorites is the only good answer here.
		if (!error && Array.isArray(data)) this.items = data;
	}

	async toggle(geniusId: number) {
		if (this.busy.includes(geniusId)) return;
		this.busy.push(geniusId);
		try {
			if (this.has(geniusId)) {
				await api.DELETE('/api/v1/favorites/{genius_id}', {
					params: { path: { genius_id: geniusId } }
				});
			} else {
				await api.POST('/api/v1/favorites', { body: { genius_id: geniusId } });
			}
			await this.load();
		} finally {
			this.busy = this.busy.filter((id) => id !== geniusId);
		}
	}
}

export const favorites = new Favorites();
