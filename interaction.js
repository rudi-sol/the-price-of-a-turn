const routes = ROUTE_DATA;
const prices = PRICE_DATA;
const price = document.querySelector('#price');
const budget = document.querySelector('#budget');
const result = document.querySelector('#result');
const cards = [...document.querySelectorAll('article')];
function fractionLabel(numerator, denominator) {
  let a = numerator, b = denominator;
  while (b !== 0) [a, b] = [b, a % b];
  return denominator === a ? String(numerator / a) : `${numerator / a}/${denominator / a}`;
}

function update() {
  const mode = document.querySelector('input[name="mode"]:checked').value;
  document.querySelector('#price-control').hidden = mode !== 'price';
  document.querySelector('#budget-control').hidden = mode !== 'budget';
  const [num, den] = prices[Number(price.value)];
  const label = fractionLabel(num, den);
  document.querySelector('#price-value').textContent = label;
  price.setAttribute('aria-valuetext', label);
  const scores = routes.map(r => mode === 'price' ? den * r.steps + num * r.turns : (r.turns <= Number(budget.value) ? r.steps : Infinity));
  const best = Math.min(...scores);
  const winners = scores.flatMap((s, i) => s === best ? [i + 1] : []);
  cards.forEach((card, i) => {
    const winning = scores[i] === best;
    card.classList.toggle('chosen', winning);
    card.querySelector('.score').textContent = (winning ? 'Selected · ' : '') + (Number.isFinite(scores[i]) ? (mode === 'price' ? `Score ${fractionLabel(scores[i], den)}` : `${scores[i]} steps within budget`) : 'Over turn budget');
  });
  result.textContent = `Route${winners.length > 1 ? 's' : ''} ${winners.join(' and ')} ${winners.length > 1 ? 'tie' : 'wins'}${mode === 'price' ? ` at turn price ${label}.` : ` with at most ${budget.value} turns.`}`;
}
document.querySelectorAll('input, select').forEach(control => control.addEventListener('input', update));
document.querySelector('#controls').hidden = false;
update();
