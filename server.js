import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'

const topics = [
  [/парол|вход|войти/, 'На странице входа нажмите «Забыли пароль?» и проверьте почту. Проверьте также папку «Спам».'],
  [/достав|заказ|трек/, 'Откройте «Мои заказы» и найдите номер отслеживания в деталях заказа.'],
  [/возврат|вернуть/, 'Откройте заказ и выберите «Оформить возврат». Сохраните номер заявки.'],
  [/оплат|плат[её]ж/, 'Сверьте статус платежа в заказе. Если деньги списались, не повторяйте оплату до обновления статуса.']
]
const assets = new Map([
  ['/', ['index.html', 'text/html']],
  ['/style.css', ['style.css', 'text/css']],
  ['/chat.js', ['chat.js', 'text/javascript']],
  ['/api.js', ['api.js', 'text/javascript']]
])

createServer(async (req, res) => {
  const path = new URL(req.url, 'http://localhost').pathname
  const json = (status, data) => {
    res.writeHead(status, {'Content-Type': 'application/json; charset=utf-8'})
    res.end(JSON.stringify(data))
  }

  if (req.method === 'POST' && path === '/api/reply') {
    try {
      let body = ''
      for await (const chunk of req) {
        body += chunk
        if (body.length > 4096) return json(413, {error: 'Запрос слишком длинный'})
      }
      const { message } = JSON.parse(body)
      if (typeof message !== 'string' || !message.trim() || message.length > 500) {
        return json(400, {error: 'Введите от 1 до 500 символов'})
      }
      const topic = topics.find(([pattern]) => pattern.test(message.toLowerCase()))
      return json(200, {reply: topic?.[1] ?? 'Уточните тему вопроса. Я могу подсказать про вход, доставку, оплату и возврат.'})
    } catch {
      return json(400, {error: 'Не удалось прочитать запрос'})
    }
  }

  const asset = assets.get(path)
  if (req.method !== 'GET' || !asset) return json(404, {error: 'Страница не найдена'})
  try {
    const file = await readFile(new URL('./public/' + asset[0], import.meta.url))
    res.writeHead(200, {'Content-Type': asset[1] + '; charset=utf-8'})
    res.end(file)
  } catch {
    json(500, {error: 'Не удалось открыть страницу'})
  }
}).listen(process.env.PORT || 3000, '127.0.0.1')
