import { fetchReply } from './api.js'

const form = document.querySelector('form')
const field = document.querySelector('#message')
const messages = document.querySelector('#messages')
const status = document.querySelector('#status')
const send = document.querySelector('#send')
const clear = document.querySelector('#clear')
const key = 'shop-support-history'
const greeting = {role: 'bot', text: 'Привет! Помогу с входом, доставкой, оплатой и возвратом.'}
let history = readHistory()

function readHistory() {
  try {
    const saved = JSON.parse(localStorage.getItem(key))
    if (Array.isArray(saved) && saved.length) return saved
  } catch {
    // Чат работает и без доступа к хранилищу.
  }
  return [greeting]
}

function render() {
  messages.replaceChildren()
  for (const {role, text} of history) {
    const item = document.createElement('li')
    item.className = role
    item.textContent = text
    messages.append(item)
  }
  messages.scrollTop = messages.scrollHeight
  try {
    localStorage.setItem(key, JSON.stringify(history))
  } catch {
    // При недоступном хранилище история остаётся в текущей вкладке.
  }
}

form.addEventListener('submit', async event => {
  event.preventDefault()
  const message = field.value.trim()
  if (!message || message.length > 500) {
    status.textContent = 'Введите от 1 до 500 символов.'
    return
  }
  if (send.disabled) return

  history.push({role: 'user', text: message})
  field.value = ''
  send.disabled = clear.disabled = field.disabled = true
  status.textContent = 'Бот печатает…'
  render()

  try {
    const [reply] = await Promise.all([
      fetchReply(message),
      new Promise(resolve => setTimeout(resolve, 600))
    ])
    history.push({role: 'bot', text: reply})
    status.textContent = ''
  } catch {
    status.textContent = 'Не удалось получить ответ. Попробуй отправить сообщение ещё раз.'
    field.value = message
  } finally {
    send.disabled = clear.disabled = field.disabled = false
    render()
    field.focus()
  }
})

clear.addEventListener('click', () => {
  history = [greeting]
  status.textContent = ''
  render()
  field.focus()
})

render()
