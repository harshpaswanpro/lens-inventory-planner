export default {
  slug: 'lens-inventory-planner', title: 'Order or wait?', h1: 'Order or <em>wait?</em>', layout: '', start: 'Check the lenses', alt: 'A dark optics lab. A beam of light goes through a wheel of lenses to an eye chart.',
  desc: 'A lens plant keeps 120 kinds of blanks. One simple stock rule fits none of them well. Can you do better?',
  intro: 'A lens plant keeps 120 kinds of lenses on its shelf. Too few, and an order is lost. Too many, and money sleeps. Six lenses are waiting for your decision. Get it right and the chart turns sharp.',
  src: 'Simulated sales of 120 lens blanks over 15 months.',
  theme: '--back:#07070f;--fog:7 7 17;--text:#f7f5ff;--soft:#b9b7d6;--panel:#11111ff5;--btn:#2a2a48;--go:#ffd98a;--goink:#241800;--hot:#ff6d8f;--mark:#8fe3ff;--rail:#2a2a48;--read:#8fe3ff;--dlg:#17172a;--hw:700;--ls:-.045em;--rad:99px;--h1:7.4vw;--h1m:15vw',
  css: '#num{font-size:clamp(50px,5.8vw,90px)}#play #acts button:not(.go){background:#3a3a66}',
  how: '<p>Each lens in the game is a real line of the reorder plan. You should order when the shelf falls to the level that covers the sales until the delivery comes, plus a spare.</p><h3>The spare</h3><p>The spare grows with how much sales jump and with how long the delivery takes. Lenses that bring the most value get the most careful spare.</p><h3>The test</h3><p>Both rules start with the same stock and see the same 91 days of sales. The levels come from the 365 days before that.</p><h3>What to be careful about</h3><p>Sales are simulated, and so are prices and delivery times. The six lenses in the game are chosen to show the difference. The result over all 120 is in the five steps.</p>'
}
