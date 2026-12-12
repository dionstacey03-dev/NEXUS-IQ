import test from 'node:test';
import assert from 'node:assert/strict';
import { buildChartSummary } from './chart-data.mjs';

test('summarizes daily totals and ranks campaigns by revenue', () => {
  const result = buildChartSummary(
    [{ date: '2026-12-10', revenue: 1200, spend: 200 }, { date: '2026-12-11', revenue: 800, spend: 100 }],
    [{ id: 'a', name: 'Alpha', channel: 'email', revenue: 800, spend: 100, return_on_ad_spend: 8 }, { id: 'b', name: 'Beta', channel: 'search', revenue: 1500, spend: 300, return_on_ad_spend: 5 }],
  );
  assert.equal(result.totalRevenue, 2000);
  assert.equal(result.totalSpend, 300);
  assert.equal(result.bestCampaign.name, 'Beta');
  assert.equal(result.campaigns[0].roas, 5);
});

test('handles empty and invalid metric values without NaN', () => {
  const result = buildChartSummary([{ date: '2026-12-12', revenue: 'bad', spend: null }], []);
  assert.equal(result.totalRevenue, 0);
  assert.equal(result.totalSpend, 0);
  assert.equal(result.bestCampaign, null);
  assert.deepEqual(result.campaigns, []);
});

test('preserves campaigns with zero spend as unavailable ROAS', () => {
  const result = buildChartSummary([], [{ id: 'c', name: 'No spend', channel: 'social', revenue: 10, spend: 0, return_on_ad_spend: null }]);
  assert.equal(result.campaigns[0].roas, null);
  assert.equal(result.bestCampaign.name, 'No spend');
});
