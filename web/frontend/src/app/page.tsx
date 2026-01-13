'use client'

import { useState, useEffect } from 'react'
import Sidebar from '@/components/Sidebar'
import WorkArea from '@/components/WorkArea'
import { Task } from '@/types'

export default function Home() {
  const [tasks, setTasks] = useState<Task[]>([])
  const [selectedTask, setSelectedTask] = useState<Task | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(true)

  // 加载任务列表
  useEffect(() => {
    loadTasks()
  }, [])

  const loadTasks = async () => {
    try {
      const response = await fetch('/api/tasks')
      const data = await response.json()
      setTasks(data.tasks || [])
    } catch (error) {
      console.error('加载任务失败:', error)
    }
  }

  const handleCreateTask = async (data: {
    mode: 'theme' | 'script'
    content: string
    style: string
    specialRequests: string
    stylePrefix: string
    enableRAG: boolean
    autoApprove: boolean
    maxRetry: number
  }) => {
    try {
      const response = await fetch('/api/tasks/create', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          mode: data.mode,
          content: data.content,
          style: data.style,
          special_requests: data.specialRequests,
          style_prefix: data.stylePrefix,
          enable_rag: data.enableRAG,
          auto_approve: data.autoApprove,
          max_retry: data.maxRetry
        }),
      })
      
      const result = await response.json()
      
      // 重新加载任务列表
      await loadTasks()
      
      // 选中新创建的任务
      const newTask = tasks.find(t => t.task_id === result.task_id)
      if (newTask) {
        setSelectedTask(newTask)
      }
      
      return result.task_id
    } catch (error) {
      console.error('创建任务失败:', error)
      throw error
    }
  }

  const handleDeleteTask = async (taskId: string) => {
    try {
      await fetch(`/api/tasks/${taskId}`, {
        method: 'DELETE',
      })
      
      // 重新加载任务列表
      await loadTasks()
      
      // 如果删除的是选中的任务，清除选择
      if (selectedTask?.task_id === taskId) {
        setSelectedTask(null)
      }
    } catch (error) {
      console.error('删除任务失败:', error)
    }
  }

  return (
    <div className="flex h-screen bg-gray-50">
      {/* 侧边栏 */}
      <Sidebar
        tasks={tasks}
        selectedTask={selectedTask}
        onSelectTask={setSelectedTask}
        onDeleteTask={handleDeleteTask}
        isOpen={sidebarOpen}
        onToggle={() => setSidebarOpen(!sidebarOpen)}
      />

      {/* 主工作区 */}
      <div className="flex-1 flex flex-col">
        {/* 顶部导航栏 */}
        <div className="bg-white border-b border-gray-200 px-6 py-4 flex items-center justify-between">
          <h1 className="text-2xl font-bold text-gray-900">AI视频生成</h1>
        </div>

        {/* 工作区 */}
        <WorkArea
          selectedTask={selectedTask}
          onCreateTask={handleCreateTask}
          onTasksUpdate={loadTasks}
        />
      </div>
    </div>
  )
}
