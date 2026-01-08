'use client'

import { useState, useEffect } from 'react'
import { Task } from '@/types'
import CreateTaskForm from './CreateTaskForm'
import TaskProgress from './TaskProgress'
import TaskResult from './TaskResult'

interface WorkAreaProps {
  selectedTask: Task | null
  onCreateTask: (theme: string, stylePrefix: string) => Promise<string>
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

  const handleCreate = async (theme: string, stylePrefix: string) => {
    const taskId = await onCreateTask(theme, stylePrefix)
    // 建立WebSocket连接监听进度
    connectWebSocket(taskId)
  }

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      {/* 头部 */}
      <div className="bg-white border-b border-gray-200 px-8 py-4">
        <h2 className="text-xl font-semibold text-gray-900">
          {currentTask ? currentTask.theme : 'AI视频生成系统'}
        </h2>
        {currentTask && (
          <p className="text-sm text-gray-500 mt-1">
            任务ID: {currentTask.task_id}
          </p>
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
              <div className="space-y-3 text-blue-800">
                <p>1. 输入你想要的视频主题，例如"一个程序员的一天"</p>
                <p>2. 选择视觉风格（可选），例如"电影感、温暖色调"</p>
                <p>3. 点击"开始生成"，系统将自动完成以下步骤：</p>
                <ul className="ml-6 space-y-1 list-disc">
                  <li>生成剧本</li>
                  <li>创建情绪板</li>
                  <li>设计分镜</li>
                  <li>生成关键帧</li>
                  <li>选择运镜</li>
                  <li>合成最终视频</li>
                </ul>
                <p>4. 整个过程大约需要5-10分钟，请耐心等待</p>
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
                    onClick={() => handleCreate(currentTask.theme, currentTask.style_prefix)}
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
