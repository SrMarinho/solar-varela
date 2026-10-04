<script setup lang="ts">
import { computed, reactive, watch } from 'vue'

import type { AbilityTarget, AbilityTargetKind } from '@/api/types'
import AppModal from '@/design-system/AppModal.vue'
import BaseButton from '@/design-system/BaseButton.vue'
import GameCard from '@/design-system/GameCard.vue'
import SuspectAvatar from '@/design-system/SuspectAvatar.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useMatchStore } from '@/stores/match'

/** Picks what an ability is aimed at. The server validates the choice again. */
const props = defineProps<{ abilityId: string | null }>()
const emit = defineEmits<{ close: [] }>()

const match = useMatchStore()
const catalog = useCatalogStore()

const ability = computed(() => (props.abilityId ? catalog.ability(props.abilityId) : null))
const kind = computed(() => (ability.value?.target ?? 'none') as AbilityTargetKind)
const open = computed({
  get: () => props.abilityId !== null,
  set: (value) => !value && emit('close'),
})

const pick = reactive<AbilityTarget>({})
watch(
  () => props.abilityId,
  () => {
    for (const key of Object.keys(pick) as (keyof AbilityTarget)[]) delete pick[key]
  },
)

const rivals = computed(() => match.players.filter((p) => p.player_id !== match.myId))
const needsPlayer = computed(() => kind.value === 'player' || kind.value === 'player_card')
const cardGroups = computed(() => {
  switch (kind.value) {
    case 'player_card':
    case 'card':
      return [
        { field: 'card_id' as const, label: 'Suspeito', cards: catalog.suspects },
        { field: 'card_id' as const, label: 'Arma', cards: catalog.weapons },
        { field: 'card_id' as const, label: 'Cômodo', cards: catalog.rooms },
      ]
    case 'suspect':
      return [{ field: 'suspect_id' as const, label: 'Suspeito', cards: catalog.suspects }]
    case 'weapon':
      return [{ field: 'weapon_id' as const, label: 'Arma', cards: catalog.weapons }]
    case 'room':
      return [{ field: 'room_id' as const, label: 'Cômodo', cards: catalog.rooms }]
    case 'trio':
      return [
        { field: 'suspect_id' as const, label: 'Suspeito', cards: catalog.suspects },
        { field: 'weapon_id' as const, label: 'Arma', cards: catalog.weapons },
        { field: 'room_id' as const, label: 'Cômodo', cards: catalog.rooms },
      ]
    default:
      return []
  }
})
const myAbilities = computed(() => match.affordances?.abilities.map((a) => a.ability_id) ?? [])

const complete = computed(() => {
  switch (kind.value) {
    case 'player':
      return !!pick.player_id
    case 'player_card':
      return !!pick.player_id && !!pick.card_id
    case 'card':
      return !!pick.card_id
    case 'suspect':
      return !!pick.suspect_id
    case 'weapon':
      return !!pick.weapon_id
    case 'room':
      return !!pick.room_id
    case 'value':
      return !!pick.value
    case 'trio':
      return !!pick.suspect_id && !!pick.weapon_id && !!pick.room_id
    case 'ability':
      return !!pick.ability_id
    default:
      return true
  }
})

async function confirm() {
  if (!props.abilityId || !complete.value) return
  const ok = await match.send({
    type: 'UseAbility',
    ability_id: props.abilityId,
    target: { ...pick },
  })
  if (ok) emit('close')
}
</script>

<template>
  <AppModal
    v-model:open="open"
    :title="ability?.name ?? ''"
    :description="ability?.description ?? ''"
    width="760px"
  >
    <template v-if="needsPlayer">
      <h3 class="label muted">Jogador</h3>
      <div class="players" role="radiogroup" aria-label="Jogador">
        <button
          v-for="p in rivals"
          :key="p.player_id"
          class="player"
          role="radio"
          :aria-checked="pick.player_id === p.player_id"
          @click="pick.player_id = p.player_id"
        >
          <SuspectAvatar :suspect-id="p.suspect_id" :size="40" />
          <span>{{ p.name }}</span>
        </button>
      </div>
    </template>

    <template v-for="group in cardGroups" :key="group.label">
      <h3 class="label muted">{{ group.label }}</h3>
      <div class="options">
        <GameCard
          v-for="card in group.cards"
          :key="card.id"
          :card-id="card.id"
          size="xs"
          interactive
          :selected="pick[group.field] === card.id"
          @select="pick[group.field] = $event"
        />
      </div>
    </template>

    <template v-if="kind === 'value'">
      <h3 class="label muted">Valor do dado</h3>
      <div class="values">
        <button
          v-for="n in 6"
          :key="n"
          class="value"
          :aria-pressed="pick.value === n"
          @click="pick.value = n"
        >
          {{ n }}
        </button>
      </div>
    </template>

    <template v-if="kind === 'ability'">
      <h3 class="label muted">Sua habilidade</h3>
      <div class="values">
        <button
          v-for="id in myAbilities"
          :key="id"
          class="value value--wide"
          :aria-pressed="pick.ability_id === id"
          @click="pick.ability_id = id"
        >
          {{ catalog.ability(id).name }}
        </button>
      </div>
    </template>

    <template #footer>
      <BaseButton variant="ghost" @click="emit('close')">Cancelar</BaseButton>
      <BaseButton
        variant="primary"
        :disabled="!complete"
        reason="Complete a escolha."
        :loading="match.sending"
        @click="confirm"
      >
        Usar · {{ ability?.cost ?? 0 }} de Intuição
      </BaseButton>
    </template>
  </AppModal>
</template>

<style scoped>
h3 {
  margin: var(--space-4) 0 var(--space-2);
}
h3:first-child {
  margin-top: 0;
}
.players,
.options,
.values {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
.player {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-md);
  background: transparent;
  cursor: pointer;
}
.player[aria-checked='true'],
.value[aria-pressed='true'] {
  border-color: var(--accent);
  color: var(--accent);
  box-shadow: inset 0 0 0 1px var(--accent);
}
.value {
  min-width: 44px;
  min-height: 44px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: transparent;
  font-weight: 700;
  cursor: pointer;
}
.value--wide {
  padding: 0 var(--space-3);
  font-weight: 600;
}
</style>
