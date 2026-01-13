'use client'

import { useState } from 'react'

interface CreateTaskFormProps {
  onSubmit: (data: TaskCreationData) => Promise<void>
}

export interface TaskCreationData {
  mode: 'theme' | 'script'
  content: string
  style: string
  specialRequests: string
  stylePrefix: string
  enableRAG: boolean
  autoApprove: boolean
  maxRetry: number
}

export default function CreateTaskForm({ onSubmit }: CreateTaskFormProps) {
  const [mode, setMode] = useState<'theme' | 'script'>('theme')
  const [content, setContent] = useState('')
  const [style, setStyle] = useState('cinematic')
  const [specialRequests, setSpecialRequests] = useState('')
  const [stylePrefix, setStylePrefix] = useState('cinematic, high quality, 4k')
  const [enableRAG, setEnableRAG] = useState(true)
  const [autoApprove, setAutoApprove] = useState(false)
  const [maxRetry, setMaxRetry] = useState(3)
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()

    if (!content.trim()) {
      alert('请输入内容')
      return
    }

    setLoading(true)
    try {
      await onSubmit({
        mode,
        content,
        style,
        specialRequests,
        stylePrefix,
        enableRAG,
        autoApprove,
        maxRetry
      })
      setContent('')
      setSpecialRequests('')
    } catch (error) {
      console.error('创建任务失败:', error)
      alert('创建任务失败，请重试')
    } finally {
      setLoading(false)
    }
  }

  const getModeDescription = () => {
    switch (mode) {
      case 'theme':
        return '🚀 使用新工作流：17个镜头精确控制，AI智能提取优化，专业电影级品质'
      case 'script':
        return '📝 基于现有剧本，通过新工作流直接开始视频制作流程'
    }
  }

  const getPlaceholder = () => {
    switch (mode) {
      case 'theme':
        return '例如：一只小猫在雨夜中寻找回家的路'
      case 'script':
        return '粘贴完整的剧本内容...'
    }
  }

  const getInputLabel = () => {
    switch (mode) {
      case 'theme':
        return '视频主题 *'
      case 'script':
        return '剧本内容 *'
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      {/* 创作模式选择 */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-3">
          创作模式 (新工作流)
        </label>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <button
            type="button"
            onClick={() => setMode('theme')}
            className={`p-4 border rounded-lg text-left transition-all ${
              mode === 'theme'
                ? 'border-blue-500 bg-blue-50 ring-2 ring-blue-200'
                : 'border-gray-200 hover:border-gray-300'
            }`}
          >
            <div className="font-medium text-gray-900">🎯 主题模式</div>
            <div className="text-sm text-gray-500 mt-1">新工作流 - 17镜头精确控制</div>
          </button>
          <button
            type="button"
            onClick={() => setMode('script')}
            className={`p-4 border rounded-lg text-left transition-all ${
              mode === 'script'
                ? 'border-blue-500 bg-blue-50 ring-2 ring-blue-200'
                : 'border-gray-200 hover:border-gray-300'
            }`}
          >
            <div className="font-medium text-gray-900">📝 剧本模式</div>
            <div className="text-sm text-gray-500 mt-1">基于现有剧本生成</div>
          </button>
        </div>
        <p className="text-sm text-gray-600 mt-2">
          {getModeDescription()}
        </p>
      </div>

      {/* 内容输入 */}
      <div>
        <label
          htmlFor="content"
          className="block text-sm font-medium text-gray-700 mb-2"
        >
          {getInputLabel()}
        </label>
        <textarea
          id="content"
          value={content}
          onChange={(e) => setContent(e.target.value)}
          placeholder={getPlaceholder()}
          rows={mode === 'script' ? 8 : 3}
          className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all resize-vertical"
          disabled={loading}
        />
      </div>

      {/* 视觉风格 */}
      <div>
        <label
          htmlFor="style"
          className="block text-sm font-medium text-gray-700 mb-2"
        >
          视觉风格
        </label>
        <select
          id="style"
          value={style}
          onChange={(e) => setStyle(e.target.value)}
          className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all"
          disabled={loading}
        >
          <option value="cinematic">电影风格</option>
          <option value="documentary">纪录片风格</option>
          <option value="anime">动漫风格</option>
          <option value="realistic">写实风格</option>
          <option value="artistic">艺术风格</option>
        </select>
      </div>

      {/* 特殊要求 */}
      <div>
        <label
          htmlFor="specialRequests"
          className="block text-sm font-medium text-gray-700 mb-2"
        >
          特殊要求 (可选)
        </label>
        <textarea
          id="specialRequests"
          value={specialRequests}
          onChange={(e) => setSpecialRequests(e.target.value)}
          placeholder="例如：重点展现情感变化，使用暖色调，慢镜头处理..."
          rows={2}
          className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all resize-vertical"
          disabled={loading}
        />
      </div>

      {/* 风格前缀 */}
      <div>
        <label
          htmlFor="stylePrefix"
          className="block text-sm font-medium text-gray-700 mb-2"
        >
          风格前缀
        </label>
        <input
          type="text"
          id="stylePrefix"
          value={stylePrefix}
          onChange={(e) => setStylePrefix(e.target.value)}
          placeholder="cinematic, high quality, 4k"
          className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all"
          disabled={loading}
        />
      </div>

      {/* 高级设置 */}
      <div className="border-t pt-6">
        <h3 className="text-sm font-medium text-gray-700 mb-4">高级设置</h3>
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <label className="text-sm font-medium text-gray-700">启用RAG审核</label>
              <p className="text-xs text-gray-500">使用知识库增强审核质量</p>
            </div>
            <input
              type="checkbox"
              checked={enableRAG}
              onChange={(e) => setEnableRAG(e.target.checked)}
              className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
              disabled={loading}
            />
          </div>

          <div className="flex items-center justify-between">
            <div>
              <label className="text-sm font-medium text-gray-700">自动审核</label>
              <p className="text-xs text-gray-500">跳过人工审核，加快生成速度</p>
            </div>
            <input
              type="checkbox"
              checked={autoApprove}
              onChange={(e) => setAutoApprove(e.target.checked)}
              className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
              disabled={loading}
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              最大重试次数
            </label>
            <select
              value={maxRetry}
              onChange={(e) => setMaxRetry(Number(e.target.value))}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all"
              disabled={loading}
            >
              <option value={1}>1次</option>
              <option value={2}>2次</option>
              <option value={3}>3次</option>
              <option value={5}>5次</option>
            </select>
          </div>
        </div>
      </div>

      {/* 提交按钮 */}
      <button
        type="submit"
        disabled={loading || !content.trim()}
        className="w-full bg-blue-600 text-white py-3 px-6 rounded-lg font-medium hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
      >
        {loading ? (
          <div className="flex items-center justify-center">
            <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white mr-2"></div>
            创建中...
          </div>
        ) : (
          '🚀 开始新工作流生成'
        )}
      </button>
    </form>
  )
}