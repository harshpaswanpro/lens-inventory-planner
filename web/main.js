import { play, num } from './case.js'
import { lab } from './scene.js'
const Q = [['Plastic CR-39', '-1.25 to -2.00', 65.81, 5, 920, 590], ['High-index 1.74', '-4.25 to -6.00', 5.10, 28, 178, 212], ['Polycarbonate', '-0.25 to -1.00', 31.49, 10, 440, 504], ['High-index 1.67', '-1.25 to -2.00', 13.19, 21, 600, 418], ['Plastic CR-39', '-3.25 to -4.00', 7.74, 5, 170, 73], ['High-index 1.74', '-0.25 to -1.00', 14.68, 28, 485, 604]]
play({
  repo: 'lens-inventory-planner', world: lab, look: { exposure: 1.0, bloom: .3, threshold: 1.1, vignette: .6 }, env: .6, bakeAt: [0, 2, 2.5], first: { i: 0, blur: 0, now: true }, replay: 'Check the lenses',
  views: { intro: t => t ? [[-1.4, 2.7, 9.6], [.3, .2, 0], 55] : [[-2.2, 2.5, 6.9], [-1.5, 1.6, 0], 50], play: t => t ? [[-1.3, 2.7, 9.8], [.35, -.1, 0], 56] : [[-1.5, 2.3, 7.4], [.35, 1.05, 0], 50], story: t => t ? [[-1.4, 2.7, 9.8], [.3, 0, 0], 55] : [[-1.2, 2.4, 7.3], [2.25, 1.6, 0], 50] },
  game(api) {
    let i = 0; const ok = []
    const ask = () => { const [n, p, d, l, s] = Q[i]; api.dots(6, i, ok); api.set({ i, blur: 24 }); api.dials([['On the shelf', num(s), ' pieces'], ['Used each day', num(d, d < 10 ? 1 : 0), ' pieces'], ['A new order takes', l, ' days']]); api.say(`${n}, ${p}`, i ? 'Order now, or wait?' : 'You keep the shelf of a lens plant. Sales jump up and down, so you want some spare. Do you order this lens now, or can it wait?'); api.acts([['Order now', () => take(true)], ['It can wait', () => take(false)]], false) }
    const take = o => { const [, , d, l, s, r] = Q[i], need = s <= r, good = o === need, days = Math.round(s / d), nd = Math.round(r / d); ok.push(good); api.dots(6, i, ok); api.set({ blur: good ? 0 : 44 }); api.snd[good ? 'good' : 'bad'](); api.dials([['The shelf lasts', days, ' days', days / 60], ['You should order at', nd, ' days', nd / 60], ['A new order takes', l, ' days', l / 60]]); api.say(good ? 'Clear' : 'Still blurry', need ? `Order now. The shelf lasts ${days} days and the delivery takes ${l}. With spare for busy days you need ${nd}.` : `It can wait. The shelf lasts ${days} days and the delivery takes only ${l}. Even with spare, ${nd} days are enough.`); api.acts([[i === 5 ? 'See the result' : 'Next lens', () => { i++; i < 6 ? ask() : end() }, 'go']]) }
    const end = () => { const n = ok.filter(Boolean).length; api.dials([['You', n, ' of 6', n / 6], ['“Order at 30 days” for every lens', 2, ' of 6', 1 / 3, true]]); api.set({ blur: n > 3 ? 0 : 20 }); api.say(`${n} of 6 right`, 'I chose six lenses that show the weak point of the simple rule. It keeps too much of the fast ones and too little of the slow ones.'); api.acts([['See the answer', api.story, 'go'], ['Play again', api.again]]) }
    ask()
  },
  steps: [
    ['33 of 120', 'lenses ran out with one simple rule', 'The rule: order at 30 days of stock and fill up to 45, for every lens. In 91 days it missed ₹7.5 lakh of sales.', { i: 1, blur: 30 }],
    ['5 or 28 days', 'to get a new delivery', 'Plastic lenses arrive in five days, so a month of them is too much. The thinnest lenses take 28 days, so a month is hardly enough. One rule cannot fit both.', { i: 4, blur: 14 }],
    ['₹15.0 to 6.4 lakh', 'less stock of the fast lenses', 'And the slow ones go from 91% served to 99%. The money moves from lenses that come quickly to lenses that do not.', { i: 0, blur: 5 }],
    ['99.1%', 'of the value served, with 9% less stock', 'Before it was 96.7%. Missed sales fall from ₹7.5 to ₹2.1 lakh. The most careful level goes to the 44 lenses that bring 80% of the value.', { i: 6, blur: 0 }],
    ['91 days', 'that the plan had never seen', 'I set the levels on a year of sales and tested them on the three months after it. Sales are simulated and quite regular. Real sales can change in ways that a year of history does not show.', { i: 3, blur: 0 }]]
})
