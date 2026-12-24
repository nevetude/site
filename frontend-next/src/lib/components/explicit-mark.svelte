<script lang="ts">
	let { class: className = '' }: { class?: string } = $props();
</script>

<!-- The Tabler `explicit` letter on the Lucide 24 grid, in the very frame of PanelTop (rect 3,3,18,18, rx 2,
     stroke 2): at the same size the two marks are the same box, corners and line weight. The size and the
     colour come with `class`. -->
<svg
	viewBox="0 0 24 24"
	role="img"
	aria-label="Explicit"
	class="shrink-0 {className}"
	fill="none"
	stroke="currentColor"
	stroke-width="2"
	stroke-linecap="round"
	stroke-linejoin="round"
>
	<title>Explicit</title>
	<rect x="3" y="3" width="18" height="18" rx="2" />
	<path d="M14.3 7.4H9.7v9.2h4.6" />
	<path d="M9.7 12h4.6" />
</svg>
