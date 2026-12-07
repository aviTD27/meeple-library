<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { listGames } from '@/api/client'
import { CATEGORIES, type GamePage } from '@/api/types'

const PAGE_SIZE = 5
const route = useRoute()
const router = useRouter()

const q = ref(String(route.query.q ?? ''))
const category = ref(String(route.query.category ?? ''))
const players = ref<string | number>(String(route.query.players ?? ''))
const available = ref(route.query.available === 'true')

const data = ref<GamePage | null>(null)
const loading = ref(false)
const error = ref('')

const page = computed(() => Number(route.query.page ?? 1) || 1)
const totalPages = computed(() =>
  data.value ? Math.max(1, Math.ceil(data.value.total / data.value.page_size)) : 1,
)

function updateQuery(extra: Record<string, string | undefined> = {}) {
  router.replace({
    query: {
      q: q.value || undefined,
      category: category.value || undefined,
      players: players.value === '' ? undefined : String(players.value),
      available: available.value ? 'true' : undefined,
      page: undefined,
      ...extra,
    },
  })
}

let timer: number | undefined
watch(q, () => {
  clearTimeout(timer)
  timer = window.setTimeout(() => updateQuery(), 300)
})
watch([category, players, available], () => updateQuery())

function goTo(p: number) {
  updateQuery({ page: p > 1 ? String(p) : undefined })
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await listGames({
      q: route.query.q as string | undefined,
      category: route.query.category as string | undefined,
      players: route.query.players ? Number(route.query.players) : undefined,
      available: route.query.available === 'true' ? true : undefined,
      page: page.value,
      page_size: PAGE_SIZE,
    })
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
watch(() => route.query, load, { immediate: true })

function playersLabel(min: number, max: number) {
  return min === max ? `${min}` : `${min}–${max}`
}
</script>

<template>
  <section class="space-y-4">
    <div class="grid gap-3 rounded-lg bg-white p-4 shadow-sm sm:grid-cols-4">
      <input v-model="q" type="search" placeholder="Search by title" class="rounded border border-gray-300 px-3 py-2" />
      <select v-model="category" class="rounded border border-gray-300 px-3 py-2">
        <option value="">All categories</option>
        <option v-for="c in CATEGORIES" :key="c" :value="c">{{ c }}</option>
      </select>
      <input v-model="players" type="number" min="1" max="20" placeholder="Number of players" class="rounded border border-gray-300 px-3 py-2" />
      <label class="flex items-center gap-2 text-sm">
        <input v-model="available" type="checkbox" /> Available only
      </label>
    </div>

    <p v-if="error" class="rounded bg-red-50 p-3 text-red-700">{{ error }}</p>
    <p v-else-if="loading && !data" class="text-gray-500">Loading…</p>
    <p v-else-if="data && data.items.length === 0" class="rounded bg-white p-6 text-center text-gray-500 shadow-sm">
      No games match these filters.
    </p>

    <table v-if="data && data.items.length" class="w-full overflow-hidden rounded-lg bg-white text-left shadow-sm">
      <thead class="bg-gray-100 text-sm text-gray-600">
        <tr>
          <th class="p-3">Title</th>
          <th class="p-3">Category</th>
          <th class="p-3">Players</th>
          <th class="p-3">Playtime</th>
          <th class="p-3">Availability</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="g in data.items" :key="g.id" class="border-t border-gray-100">
          <td class="p-3">
            <RouterLink :to="`/games/${g.id}`" class="font-medium text-indigo-700 hover:underline">{{ g.title }}</RouterLink>
          </td>
          <td class="p-3 capitalize">{{ g.category }}</td>
          <td class="p-3">{{ playersLabel(g.min_players, g.max_players) }}</td>
          <td class="p-3">{{ g.playtime_minutes }} min</td>
          <td class="p-3" :class="g.copies_available > 0 ? 'text-green-700' : 'text-gray-400'">
            {{ g.copies_available }} / {{ g.copies_owned }} available
          </td>
        </tr>
      </tbody>
    </table>

    <div v-if="data && data.total > 0" class="flex items-center justify-between text-sm">
      <button :disabled="page <= 1" class="rounded border border-gray-300 bg-white px-3 py-1 disabled:opacity-40" @click="goTo(page - 1)">
        Previous
      </button>
      <span>Page {{ page }} of {{ totalPages }} · {{ data.total }} games</span>
      <button :disabled="page >= totalPages" class="rounded border border-gray-300 bg-white px-3 py-1 disabled:opacity-40" @click="goTo(page + 1)">
        Next
      </button>
    </div>
  </section>
</template>