<script setup lang="ts">
import { reactive, ref, watch, type Ref } from 'vue'
import { ApiError, getGame, lendGame, returnLoan, updateGame } from '@/api/client'
import { CATEGORIES, EDITABLE, type GameDetail, type GameForm, type GamePatch } from '@/api/types'

const props = defineProps<{ id: string }>()

const game = ref<GameDetail | null>(null)
const loadError = ref('')
const busy = ref(false)

const form = reactive<GameForm>({
  title: '', category: 'strategy', min_players: 1, max_players: 1,
  playtime_minutes: 5, min_age: 3, copies_owned: 0,
})
const formErrors = ref<Record<string, string>>({})
const formMessage = ref('')
const saved = ref(false)

const lend = reactive({ borrower_name: '', due_at: '' })
const lendErrors = ref<Record<string, string>>({})
const lendMessage = ref('')
const loanMessage = ref('')

const numberFields = [
  { key: 'min_players', label: 'Min players' },
  { key: 'max_players', label: 'Max players' },
  { key: 'playtime_minutes', label: 'Playtime (minutes)' },
  { key: 'min_age', label: 'Min age' },
  { key: 'copies_owned', label: 'Copies owned' },
] as const

function localDate(offsetDays: number) {
  const d = new Date()
  d.setDate(d.getDate() + offsetDays)
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${d.getFullYear()}-${m}-${day}`
}
const minDue = localDate(1)
const maxDue = localDate(60)

async function load() {
  loadError.value = ''
  try {
    const g = await getGame(Number(props.id))
    game.value = g
    for (const key of EDITABLE) Object.assign(form, { [key]: g[key] })
  } catch (e) {
    loadError.value = (e as Error).message
  }
}
watch(() => props.id, load, { immediate: true })

function showError(e: unknown, fieldErrors: Ref<Record<string, string>>, message: Ref<string>) {
  if (e instanceof ApiError) {
    fieldErrors.value = e.fieldErrors
    message.value = Object.keys(e.fieldErrors).length ? '' : e.message
  } else {
    message.value = 'Network error, please try again.'
  }
}

async function save() {
  if (!game.value) return
  busy.value = true
  formErrors.value = {}
  formMessage.value = ''
  saved.value = false
  const patch: GamePatch = {}
  for (const key of EDITABLE) {
    if (form[key] !== game.value[key]) Object.assign(patch, { [key]: form[key] })
  }
  try {
    if (Object.keys(patch).length) await updateGame(game.value.id, patch)
    await load()
    saved.value = true
  } catch (e) {
    showError(e, formErrors, formMessage)
  } finally {
    busy.value = false
  }
}

async function lendCopy() {
  if (!game.value) return
  busy.value = true
  lendErrors.value = {}
  lendMessage.value = ''
  try {
    await lendGame(game.value.id, lend.borrower_name, lend.due_at)
    lend.borrower_name = ''
    lend.due_at = ''
    await load()
  } catch (e) {
    showError(e, lendErrors, lendMessage)
  } finally {
    busy.value = false
  }
}

async function giveBack(loanId: number) {
  busy.value = true
  loanMessage.value = ''
  try {
    await returnLoan(loanId)
  } catch (e) {
    loanMessage.value = (e as Error).message
  } finally {
    await load()
    busy.value = false
  }
}
</script>

<template>
  <p v-if="loadError" class="rounded bg-red-50 p-3 text-red-700">{{ loadError }}</p>
  <p v-else-if="!game" class="text-gray-500">Loading…</p>

  <div v-else class="space-y-6">
    <RouterLink to="/" class="text-sm text-indigo-700 hover:underline">← Back to catalog</RouterLink>

    <div class="rounded-lg bg-white p-4 shadow-sm">
      <h1 class="text-2xl font-semibold">{{ game.title }}</h1>
      <p class="text-sm text-gray-500">SKU {{ game.sku }} (cannot be changed)</p>
      <p class="mt-2 font-medium" :class="game.copies_available > 0 ? 'text-green-700' : 'text-gray-500'">
        {{ game.copies_available }} / {{ game.copies_owned }} available
      </p>
    </div>

    <form class="space-y-4 rounded-lg bg-white p-4 shadow-sm" @submit.prevent="save">
      <h2 class="text-lg font-semibold">Edit game</h2>
      <p v-if="formMessage" class="rounded bg-red-50 p-3 text-red-700">{{ formMessage }}</p>
      <p v-if="saved" class="rounded bg-green-50 p-3 text-green-700">Saved.</p>

      <div class="grid gap-4 sm:grid-cols-2">
        <label class="block">
          <span class="text-sm text-gray-600">Title</span>
          <input v-model="form.title" class="mt-1 w-full rounded border border-gray-300 px-3 py-2" />
          <span v-if="formErrors.title" class="mt-1 block text-sm text-red-600">{{ formErrors.title }}</span>
        </label>
        <label class="block">
          <span class="text-sm text-gray-600">Category</span>
          <select v-model="form.category" class="mt-1 w-full rounded border border-gray-300 px-3 py-2">
            <option v-for="c in CATEGORIES" :key="c" :value="c">{{ c }}</option>
          </select>
          <span v-if="formErrors.category" class="mt-1 block text-sm text-red-600">{{ formErrors.category }}</span>
        </label>
        <label v-for="f in numberFields" :key="f.key" class="block">
          <span class="text-sm text-gray-600">{{ f.label }}</span>
          <input v-model.number="form[f.key]" type="number" class="mt-1 w-full rounded border border-gray-300 px-3 py-2" />
          <span v-if="formErrors[f.key]" class="mt-1 block text-sm text-red-600">{{ formErrors[f.key] }}</span>
        </label>
      </div>

      <button :disabled="busy" class="rounded bg-indigo-600 px-4 py-2 text-white disabled:opacity-50">Save</button>
    </form>

    <div class="rounded-lg bg-white p-4 shadow-sm">
      <h2 class="mb-3 text-lg font-semibold">Active loans</h2>
      <p v-if="loanMessage" class="mb-3 rounded bg-red-50 p-3 text-red-700">{{ loanMessage }}</p>
      <p v-if="game.active_loans.length === 0" class="text-gray-500">No active loans.</p>
      <ul v-else class="divide-y divide-gray-100">
        <li v-for="loan in game.active_loans" :key="loan.id" class="flex items-center justify-between py-2">
          <span>
            <strong>{{ loan.borrower_name }}</strong> · borrowed {{ loan.borrowed_at }} · due {{ loan.due_at }}
            <span v-if="loan.overdue" class="ml-2 rounded bg-red-100 px-2 py-0.5 text-xs text-red-700">Overdue</span>
          </span>
          <button :disabled="busy" class="rounded border border-gray-300 px-3 py-1 text-sm disabled:opacity-50" @click="giveBack(loan.id)">
            Return
          </button>
        </li>
      </ul>
    </div>

    <form class="space-y-3 rounded-lg bg-white p-4 shadow-sm" @submit.prevent="lendCopy">
      <h2 class="text-lg font-semibold">Lend a copy</h2>
      <p v-if="lendMessage" class="rounded bg-red-50 p-3 text-red-700">{{ lendMessage }}</p>
      <div class="grid gap-4 sm:grid-cols-2">
        <label class="block">
          <span class="text-sm text-gray-600">Borrower name</span>
          <input v-model="lend.borrower_name" class="mt-1 w-full rounded border border-gray-300 px-3 py-2" />
          <span v-if="lendErrors.borrower_name" class="mt-1 block text-sm text-red-600">{{ lendErrors.borrower_name }}</span>
        </label>
        <label class="block">
          <span class="text-sm text-gray-600">Due date (optional, default +14 days)</span>
          <input v-model="lend.due_at" type="date" :min="minDue" :max="maxDue" class="mt-1 w-full rounded border border-gray-300 px-3 py-2" />
          <span v-if="lendErrors.due_at" class="mt-1 block text-sm text-red-600">{{ lendErrors.due_at }}</span>
        </label>
      </div>
      <button :disabled="busy" class="rounded bg-indigo-600 px-4 py-2 text-white disabled:opacity-50">Lend</button>
    </form>
  </div>
</template>