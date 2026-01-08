'use client'

import { useState } from 'react'

interface CreateTaskFormProps {
  onSubmit: (theme: string, stylePrefix: string) => Promise<void>
}

export default function CreateTaskForm({ onSubmit }: CreateTaskFormProps) {
  const [theme, setTheme] = useState('')
  const [stylePrefix, setStylePrefix] = useState('cinematic, high quality, 4k')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()

    if (!theme.trim()) {
      alert('请输入视频主题')
      return
    }

    setLoading(true)
    try {
      await onSubmit(theme, stylePrefix)
      setTheme('')
    } catch (error) {
      console.error('创建任务失败:', error)
      alert('创建任务失败，请重试')
    } finally {
      setLoading(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      {/* 主题输入 */}
      <div>
        <label
          htmlFor="theme"
          className="block text-sm font-medium text-gray-700 mb-2"
        >
          视频主题 *
        </label>
        <input
          type="text"
          id="theme"
          value={theme}
          onChange={(e) => setTheme(e.target.value)}
          placeholder="例如：一个程序员的一天"
          className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary focus:border-transparent outline-none transition-all"
          disabled={loading}
        />
      </div>

      {/* 风格前缀 */}
      <div>
        <label
          htmlFor="style"
          className="block text-sm font-medium text-gray-700 mb-2"
        >
          视觉风格（可选）
        </label>
        <input
          type="text"
          id="style"
          value={stylePrefix}
          onChange={(e) => setStylePrefix(e.target.value)}
          placeholder="例如：cinematic, warm tone, modern"
          className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary focus:border-transparent outline-none transition-all"
          disabled={loading}
        />
        <p className="text-sm text-gray-500 mt-1">
          描述你想要的视觉风格，如"电影感、温暖色调、现代风格"
        </p>
      </div>

      {/* 提交按钮 */}
      <button
        type="submit"
        disabled={loading}
        className="w-full px-6 py-3 bg-primary text-white rounded-lg font-medium hover:bg-primary/90 focus:ring-4 focus:ring-primary/20 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
      >
        {loading ? (
          <span className="flex items-center justify-center">
            <svg
              className="animate-spin -ml-1 mr-3 h-5 w-5 text-white"
              xmlns="http://www.w3.org/2000/svg"
              fill="none"
              viewBox="0 0 24 24"
            >
              <circle
                className="opacity-25"
                cx="12"
                cy="12"
                r="10"
                stroke="currentColor"
                strokeWidth="4"
              ></circle>
              <path
                className="opacity-75"
                fill="currentColor"
                d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
              ></path>
            </svg>
            创建中...
          </span>
        ) : (
          '开始生成'
        )}
      </button>
    </form>
  )
}
