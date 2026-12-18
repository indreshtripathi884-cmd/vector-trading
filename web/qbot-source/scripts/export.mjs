import { readFileSync, writeFileSync } from 'node:fs'

// Keep the static host entry and the portable copy identical, including license notices.
const thirdParty = [
  ['Inter', '@fontsource-variable/inter'],
  ['Country flags', 'flag-icons'],
  ['Lucide icons', 'lucide-react'],
  ['React, React DOM and Scheduler', 'react'],
]
const notices = thirdParty
  .map(([title, pkg]) => `${title}\n\n${readFileSync(`node_modules/${pkg}/LICENSE`, 'utf8').trim()}`)
  .join('\n\n\n')
const entry = 'dist/index.html'
const output = readFileSync(entry, 'utf8').replace(
  '</body>',
  `<!--\n${notices.replaceAll('--', '—')}\n-->\n</body>`,
)
writeFileSync(entry, output)
writeFileSync('Q-bot.html', output)
