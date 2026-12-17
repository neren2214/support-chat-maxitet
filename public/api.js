export async function fetchReply(message) {
  const response = await fetch('/api/reply', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({message}),
    signal: AbortSignal.timeout(8000)
  })
  if (!response.ok) throw new Error('Сервис недоступен')
  const data = await response.json()
  return data.reply
}
