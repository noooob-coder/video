'use client'

import { useState, useEffect } from 'react'
import { Task } from '@/types'
import CreateTaskForm from './CreateTaskForm'
import TaskProgress from './TaskProgress'
import TaskResult from './TaskResult'

interface WorkAreaProps {
  selectedTask: Task | null
  onCreateTask: (data: {
    mode: 'inspiration' | 'theme' | 'script'
    content: string
    stylePrefix: string
    enableRAG: boolean
    enableCRAG: boolean
    autoApprove: boolean
  }) => Promise<string>
  onTasksUpdate: () => void
}

export default function WorkArea({
  selectedTask,
  onCreateTask,
  onTasksUpdate,
}: WorkAreaProps) {
  const [currentTask, setCurrentTask] = useState<Task | null>(selectedTask)
  const [ws, setWs] = useState<WebSocket | null>(null)

  // 当选中任务变化时更新
  useEffect(() => {
    setCurrentTask(selectedTask)

    // 如果有任务且正在处理中，建立WebSocket连接
    if (selectedTask && selectedTask.status === 'processing') {
      connectWebSocket(selectedTask.task_id)
    }

    return () => {
      if (ws) {
        ws.close()
      }
    }
  }, [selectedTask])

  const connectWebSocket = (taskId: string) => {
    // 关闭旧连接
    if (ws) {
      ws.close()
    }

    // 建立新连接
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/ws/${taskId}`
    const newWs = new WebSocket(wsUrl)

    newWs.onopen = () => {
      console.log('WebSocket连接已建立')
    }

    newWs.onmessage = (event) => {
      const data = JSON.parse(event.data)
      setCurrentTask(data)

      // 如果任务完成，刷新任务列表
      if (data.status === 'completed' || data.status === 'failed') {
        onTasksUpdate()
      }
    }

    newWs.onerror = (error) => {
      console.error('WebSocket错误:', error)
    }

    newWs.onclose = () => {
      console.log('WebSocket连接已关闭')
    }

    setWs(newWs)

    // 发送心跳
    const heartbeat = setInterval(() => {
      if (newWs.readyState === WebSocket.OPEN) {
        newWs.send('ping')
      }
    }, 5000)

    return () => {
      clearInterval(heartbeat)
      newWs.close()
    }
  }

  const handleCreate = async (data: {
    mode: 'inspiration' | 'theme' | 'script'
    content: string
    stylePrefix: string
    enableRAG: boolean
    enableCRAG: boolean
    autoApprove: boolean
  }) => {
    const taskId = await onCreateTask(data)
    // 建立WebSocket连接监听进度
    connectWebSocket(taskId)
  }

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      {/* 头部 */}
      <div className="bg-white border-b border-gray-200 px-8 py-4">
        <h2 className="text-xl font-semibold text-gray-900">
          {currentTask ? (currentTask.content || currentTask.theme || '任务详情') : 'AI视频生成系统'}
        </h2>
        {currentTask && (
          <div className="text-sm text-gray-500 mt-1 space-y-1">
            <p>任务ID: {currentTask.task_id}</p>
            {currentTask.mode && (
              <p>模式: {
                currentTask.mode === 'inspiration' ? '💡 灵感模式' :
                currentTask.mode === 'theme' ? '🎯 主题模式' :
                '📝 剧本模式'
              }</p>
            )}
            {currentTask.current_stage && (
              <p>当前阶段: {currentTask.current_stage}</p>
            )}
          </div>
        )}
      </div>

      {/* 主内容区 */}
      <div className="flex-1 overflow-y-auto p-8">
        {!currentTask ? (
          // 欢迎界面
          <div className="max-w-2xl mx-auto">
            <div className="text-center mb-8">
              <h1 className="text-4xl font-bold text-gray-900 mb-4">
                欢迎使用AI视频生成系统
              </h1>
              <p className="text-lg text-gray-600">
                输入主题，让AI为你创作专业视频
              </p>
            </div>

            <CreateTaskForm onSubmit={handleCreate} />

            {/* 使用指南 */}
            <div className="mt-12 bg-blue-50 rounded-lg p-6">
              <h3 className="text-lg font-semibold text-blue-900 mb-4">
                📖 使用指南
              </h3>
              <div className="space-y-4 text-blue-800">
                <div>
                  <h4 className="font-medium mb-2">💡 灵感模式 - 从想法到视频</h4>
                  <p className="text-sm mb-2">适合：有模糊想法，需要系统帮助发展</p>
                  <ul className="ml-4 space-y-1 list-disc text-sm">
                    <li>Stage 1: 概念设计 - 将灵感发展为结构化概念</li>
                    <li>Stage 3: 剧本撰写 - 基于概念生成完整剧本</li>
                    <li>Stage 4-7: 视频制作 - 情绪板→角色→关键帧→视频</li>
                  </ul>
                </div>
                
                <div>
                  <h4 className="font-medium mb-2">🎯 主题模式 - 快速生成</h4>
                  <p className="text-sm mb-2">适合：主题明确，快速制作视频</p>
                  <ul className="ml-4 space-y-1 list-disc text-sm">
                    <li>直接从主题生成剧本</li>
                    <li>自动创建情绪板和视觉风格</li>
                    <li>生成关键帧并制作视频</li>
                  </ul>
                </div>
                
                <div>
                  <h4 className="font-medium mb-2">📝 剧本模式 - 现有剧本</h4>
                  <p className="text-sm mb-2">适合：已有剧本，直接制作视频</p>
                  <ul className="ml-4 space-y-1 list-disc text-sm">
                    <li>上传或粘贴现有剧本</li>
                    <li>自动分析并生成视觉元素</li>
                    <li>快速完成视频制作</li>
                  </ul>
                </div>
                
                <div className="border-t border-blue-200 pt-3 mt-4">
                  <h4 className="font-medium mb-2">🚀 智能增强功能</h4>
                  <ul className="ml-4 space-y-1 list-disc text-sm">
                    <li><strong>RAG增强审核</strong>: 使用知识库提升质量</li>
                    <li><strong>CRAG智能检索</strong>: 自动寻找相关参考案例</li>
                    <li><strong>自动审核</strong>: 跳过人工审核，加速生成</li>
                  </ul>
                </div>
                
                <p className="text-sm border-t border-blue-200 pt-3 mt-4">
                  💡 <strong>建议</strong>: 首次使用推荐选择"主题模式"，熟悉流程后可尝试"灵感模式"进行更深度的创作
                </p>
              </div>
            </div>
          </div>
        ) : currentTask.status === 'processing' || currentTask.status === 'pending' ? (
          // 进度显示
          <TaskProgress task={currentTask} />
        ) : currentTask.status === 'completed' ? (
          // 结果展示
          <TaskResult task={currentTask} />
        ) : (
          // 错误显示
          <div className="max-w-2xl mx-auto">
            <div className="bg-red-50 border border-red-200 rounded-lg p-6">
              <div className="flex items-start">
                <svg
                  className="w-6 h-6 text-red-600 mt-0.5"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
                  />
                </svg>
                <div className="ml-3">
                  <h3 className="text-lg font-semibold text-red-900">
                    任务执行失败
                  </h3>
                  <p className="text-red-700 mt-2">{currentTask.error}</p>
                  <button
                    onClick={() => handleCreate({
                      mode: currentTask.mode || 'theme',
                      content: currentTask.content || currentTask.theme || '',
                      stylePrefix: currentTask.style_prefix || 'cinematic, high quality, 4k',
                      enableRAG: currentTask.enable_rag || true,
                      enableCRAG: currentTask.enable_crag || true,
                      autoApprove: currentTask.auto_approve || false
                    })}
                    className="mt-4 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors"
                  >
                    重试
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
