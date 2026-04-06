import { useEffect, useState } from 'react'
import { CheckCircle } from 'lucide-react'

interface ToastMessage {
  id: number
  text: string
}

let addToastFn: ((text: string) => void) | null = null

export function toast(text: string) {
  addToastFn?.(text)
}

export function ToastContainer() {
  const [messages, setMessages] = useState<ToastMessage[]>([])

  useEffect(() => {
    addToastFn = (text: string) => {
      const id = Date.now()
      setMessages(prev => [...prev, { id, text }])
      setTimeout(() => {
        setMessages(prev => prev.filter(m => m.id !== id))
      }, 3000)
    }
    return () => { addToastFn = null }
  }, [])

  return (
    <div className="fixed bottom-6 right-6 flex flex-col gap-2 z-50">
      {messages.map(msg => (
        <div
          key={msg.id}
          className="flex items-center gap-2 bg-slate-900 text-white text-sm font-medium px-4 py-3 rounded-xl shadow-xl animate-in slide-in-from-bottom-2"
        >
          <CheckCircle className="w-4 h-4 text-green-400 shrink-0" />
          {msg.text}
        </div>
      ))}
    </div>
  )
}
