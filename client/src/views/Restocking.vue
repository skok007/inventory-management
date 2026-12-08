<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('restocking.loadingRecommendations') }}</div>
    <!-- Only a failed first load blocks the view; later errors are banners so the controls stay usable -->
    <div v-else-if="loadError && !hasLoaded" class="error">{{ loadError }}</div>
    <div v-else>
      <div v-if="loadError" class="message error-message">{{ loadError }}</div>
      <div class="card budget-card">
        <div class="budget-header">
          <label for="budget-slider" class="budget-label">{{ t('restocking.budget') }}</label>
          <span class="budget-value">{{ money(budget) }}</span>
        </div>
        <input
          id="budget-slider"
          v-model.number="budget"
          class="budget-slider"
          type="range"
          min="0"
          :max="sliderMax"
          :step="STEP"
          :disabled="nothingToRestock"
          :style="{ '--fill': fillPercent + '%' }"
          @input="onBudgetInput"
        />
        <div class="budget-scale">
          <span>{{ money(0) }}</span>
          <span>{{ money(sliderMax) }}</span>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ money(budget) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.plannedSpend') }}</div>
          <div class="stat-value">{{ planStale ? EN_DASH : money(totalCost) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ planStale ? EN_DASH : money(remaining) }}</div>
        </div>
      </div>

      <div v-if="submitSuccess" class="message success-message">
        {{ submitSuccess }}
        <span v-if="orderPlaced"> {{ t('restocking.orderPlacedHint') }}</span>
      </div>
      <div v-if="submitError" class="message error-message">{{ submitError }}</div>

      <div class="card" :class="{ refreshing, stale: planStale }">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendedItems') }} ({{ items.length }})</h3>
          <button
            type="button"
            class="place-order-btn"
            :disabled="!canPlaceOrder"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>
        <div v-if="showStaleNotice" class="stale-notice" role="status">{{ t('restocking.stalePlanNotice') }}</div>
        <div v-if="items.length === 0" class="empty">
          {{ nothingToRestock ? t('restocking.nothingToRestock') : t('restocking.noRecommendations') }}
        </div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.item') }}</th>
                <th class="num">{{ t('restocking.table.onHand') }}</th>
                <th class="num">{{ t('restocking.table.onOrder') }}</th>
                <th class="num">{{ t('restocking.table.forecastedDemand') }}</th>
                <th class="num">{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.lineCost') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in items" :key="item.sku">
                <td><strong>{{ item.sku }}</strong></td>
                <td>{{ translateProductName(item.name) }}</td>
                <td class="num">{{ item.quantity_on_hand.toLocaleString() }}</td>
                <td class="num">{{ (item.quantity_on_order ?? 0).toLocaleString() }}</td>
                <td class="num">{{ item.forecasted_demand.toLocaleString() }}</td>
                <td class="num"><strong>{{ item.quantity.toLocaleString() }}</strong></td>
                <td class="num">{{ unitMoney(item.unit_cost) }}</td>
                <td class="num">{{ money(item.line_cost) }}</td>
                <td class="num">{{ t('orders.leadTimeDays', { count: item.lead_time_days }) }}</td>
              </tr>
            </tbody>
            <tfoot>
              <tr>
                <td colspan="7" class="num"><strong>{{ t('restocking.totalCost') }}</strong></td>
                <td class="num"><strong>{{ planStale ? EN_DASH : money(totalCost) }}</strong></td>
                <td></td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const STEP = 5000
const DEBOUNCE_MS = 250
const EN_DASH = '\u2013' // shown in place of stats that belong to an outdated plan

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, translateProductName } = useI18n()

    const loading = ref(true)       // initial load only; slider updates use `refreshing`
    const refreshing = ref(false)
    const loadError = ref(null)
    const submitting = ref(false)
    const submitSuccess = ref('')
    const submitError = ref('')
    const hasLoaded = ref(false)    // true after the first successful fetch
    const planStale = ref(false)    // slider moved and the matching plan hasn't arrived
    const orderPlaced = ref(false)  // current plan already submitted

    const budget = ref(0)           // always USD; converted only for display
    const maxBudget = ref(0)
    const items = ref([])
    const totalCost = ref(0)

    // Slider max: cost to cover all shortfalls, rounded up to the step
    const sliderMax = computed(() => Math.max(STEP, Math.ceil(maxBudget.value / STEP) * STEP))
    // Nothing left to plan: every shortfall is covered (uses max_budget, not the STEP-floored slider max)
    const nothingToRestock = computed(() => hasLoaded.value && maxBudget.value === 0)
    const remaining = computed(() => Math.max(0, budget.value - totalCost.value))
    const fillPercent = computed(() => Math.min(100, Math.max(0, (budget.value / sliderMax.value) * 100)))

    const money = (amount) => formatCurrency(amount, currentCurrency.value)
    // Unit costs are fractional (e.g. 42.50), so keep cents for USD
    const unitMoney = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)

    // Each request gets an id; only the latest one may update state (ignores stale responses)
    let requestId = 0
    let debounceTimer = null
    let inputVersion = 0            // bumped on every slider move; detects moves during a submit

    // Place Order is only allowed when the shown plan matches the slider and hasn't just been submitted
    const canPlaceOrder = computed(() =>
      items.value.length > 0 && !submitting.value && !refreshing.value &&
      !planStale.value && !orderPlaced.value
    )

    // Dimming and dashes cover the whole stale period (brief on success). The explanatory label
    // is only shown after a failed refresh, so a normal slider drag doesn't flash text in and out.
    const showStaleNotice = computed(() => planStale.value && !!loadError.value)

    const fetchRecommendations = async ({ initial = false, keepLoading = false } = {}) => {
      const myId = ++requestId
      if (initial) loading.value = true
      else refreshing.value = true
      try {
        const data = await api.getRestockingRecommendations(budget.value)
        if (myId !== requestId) return
        items.value = data.items
        totalCost.value = data.total_cost
        maxBudget.value = data.max_budget
        loadError.value = null
        hasLoaded.value = true
        planStale.value = false
        // After an order the max can shrink (to 0 when fully covered); keep the budget on the slider.
        // Any budget >= max_budget yields the same plan, so no refetch is needed.
        if (budget.value > sliderMax.value) budget.value = sliderMax.value
      } catch (err) {
        if (myId !== requestId) return
        loadError.value = `${t('restocking.errors.load')}: ${err.message}`
      } finally {
        // Stale responses leave flags alone; a pending debounce keeps `refreshing` until its own fetch finishes
        if (myId === requestId && debounceTimer === null) {
          if (!keepLoading) loading.value = false
          refreshing.value = false
        }
      }
    }

    const onBudgetInput = () => {
      inputVersion++
      submitSuccess.value = ''
      submitError.value = ''
      orderPlaced.value = false     // moving the slider re-enables ordering
      // Invalidate any in-flight request so its (old) plan can't be applied
      requestId++
      // Hold the Place Order button until the plan matches the slider
      planStale.value = true
      refreshing.value = true
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(() => {
        debounceTimer = null
        fetchRecommendations()
      }, DEBOUNCE_MS)
    }

    const placeOrder = async () => {
      // Guard against clicks while the plan is out of sync with the slider
      if (!canPlaceOrder.value || debounceTimer !== null) return
      const version = inputVersion
      submitting.value = true
      submitSuccess.value = ''
      submitError.value = ''
      try {
        const order = await api.createRestockingOrder({
          items: items.value.map(i => ({ sku: i.sku, quantity: i.quantity }))
        })
        submitSuccess.value = t('restocking.orderPlaced', { orderNumber: order.order_number })
        // Block re-submitting the just-placed plan until the slider moves (unless it already
        // moved mid-submit); the refetch below normally returns a smaller plan as items are now on order
        if (version === inputVersion) orderPlaced.value = true
      } catch (err) {
        submitError.value = err.response?.data?.detail || `${t('restocking.errors.submit')}: ${err.message}`
        return
      } finally {
        submitting.value = false
      }
      // Best-effort refresh; a failure shows as a separate banner and never hides the success message
      if (version === inputVersion && debounceTimer === null) await fetchRecommendations()
    }

    onMounted(async () => {
      // budget=0 returns no items but tells us max_budget; then default the slider to the max.
      // Keep `loading` on across both fetches to avoid flashing the empty state at budget 0.
      await fetchRecommendations({ initial: true, keepLoading: true })
      if (!loadError.value && maxBudget.value > 0) {
        budget.value = sliderMax.value
        await fetchRecommendations({ initial: true })
      } else {
        loading.value = false
      }
    })

    onBeforeUnmount(() => {
      clearTimeout(debounceTimer)
      requestId++ // invalidate any in-flight request
    })

    return {
      t, STEP, EN_DASH, planStale, showStaleNotice, loading, refreshing, loadError, hasLoaded, orderPlaced, canPlaceOrder, submitting, submitSuccess, submitError,
      budget, items, totalCost, sliderMax, nothingToRestock, remaining, fillPercent,
      money, unitMoney, onBudgetInput, placeOrder, translateProductName
    }
  }
}
</script>

<style scoped>
.budget-card {
  padding: 1.25rem 1.5rem;
  margin-bottom: 1.5rem;
}

.budget-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.75rem;
}

.budget-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: #64748b;
}

.budget-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  -webkit-appearance: none;
  appearance: none;
  width: 100%;
  height: 6px;
  border-radius: 3px;
  outline: none;
  cursor: pointer;
  /* --fill paints the track blue up to the thumb */
  background: linear-gradient(to right, #2563eb var(--fill), #e2e8f0 var(--fill));
}

.budget-slider::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #2563eb;
  border: 3px solid #fff;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.35);
}

.budget-slider::-moz-range-thumb {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #2563eb;
  border: 3px solid #fff;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.35);
}

.budget-slider:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.budget-slider:focus-visible {
  outline: 2px solid #93c5fd;
  outline-offset: 4px;
}

.budget-scale {
  display: flex;
  justify-content: space-between;
  margin-top: 0.5rem;
  font-size: 0.75rem;
  color: #64748b;
}

.place-order-btn {
  background: #2563eb;
  color: #fff;
  border: none;
  border-radius: 8px;
  padding: 0.625rem 1.25rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
}

.place-order-btn:hover:not(:disabled) {
  background: #1d4ed8;
}

.place-order-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.message {
  padding: 0.75rem 1rem;
  border-radius: 8px;
  margin-bottom: 1rem;
  font-size: 0.875rem;
}

.success-message {
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  color: #166534;
}

.error-message {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #991b1b;
}

.table-container {
  transition: opacity 0.2s ease;
}

.refreshing .table-container {
  opacity: 0.6;
}

/* Outdated plan: dim the table; declared after .refreshing so it wins at equal specificity */
.stale .table-container {
  opacity: 0.5;
  transition: opacity 0.2s ease;
}

.stale-notice {
  padding: 0.5rem 1.5rem;
  font-size: 0.8125rem;
  color: #64748b;
  background: #f8fafc;
  border-bottom: 1px solid #e2e8f0;
}

.empty {
  padding: 2rem;
  text-align: center;
  color: #64748b;
}

.num {
  text-align: right;
}
</style>
