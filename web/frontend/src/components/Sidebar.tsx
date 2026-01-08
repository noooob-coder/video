import { Task } from '@/types'

interface SidebarProps {
  tasks: Task[]
  selectedTask: Task | null
  onSelectTask: (task: Task) => void
  onDeleteTask: (taskId: string) => void
  isOpen: boolean
  onToggle: () => void
}

export default function Sidebar({
  tasks,
  selectedTask,
  onSelectTask,
  onDeleteTask,
  isOpen,
  onToggle,
}: SidebarProps) {
  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
        return 'bg-green-100 text-green-800'
      case 'processing':
        return 'bg-blue-100 text-blue-800'
      case 'failed':
        return 'bg-red-100 text-red-800'
      default:
        return 'bg-gray-100 text-gray-800'
    }
  }

  const getStatusText = (status: string) => {
    switch (status) {
      case 'completed':
        return '已完成'
      case 'processing':
        return '处理中'
      case 'failed':
        return '失败'
      default:
        return '等待中'
    }
  }

  return (
    <>
      {/* 移动端切换按钮 */}
      <button
        onClick={onToggle}
        className="lg:hidden fixed top-4 left-4 z-50 p-2 bg-white rounded-lg shadow-lg"
      >
        <svg
          className="w-6 h-6"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M4 6h16M4 12h16M4 18h16"
          />
        </svg>
      </button>

      {/* 侧边栏 */}
      <div
        className={`${
          isOpen ? 'translate-x-0' : '-translate-x-full'
        } lg:translate-x-0 fixed lg:relative z-40 w-80 h-full bg-white border-r border-gray-200 transition-transform duration-300 ease-in-out flex flex-col`}
      >
        {/* 头部 */}
        <div className="p-6 border-b border-gray-200">
          <h1 className="text-2xl font-bold text-gray-900">AI视频生成</h1>
          <p className="text-sm text-gray-500 mt-1">历史任务</p>
        </div>

        {/* 任务列表 */}
        <div className="flex-1 overflow-y-auto p-4 space-y-2">
          {tasks.length === 0 ? (
            <div className="text-center text-gray-500 mt-8">
              <p>暂无任务</p>
              <p className="text-sm mt-2">点击右侧创建新任务</p>
            </div>
          ) : (
            tasks.map((task) => (
              <div
                key={task.task_id}
                onClick={() => onSelectTask(task)}
                className={`p-4 rounded-lg cursor-pointer transition-all ${
                  selectedTask?.task_id === task.task_id
                    ? 'bg-primary text-white shadow-md'
                    : 'bg-gray-50 hover:bg-gray-100'
                }`}
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1 min-w-0">
                    <h3 className="font-medium truncate">{task.theme}</h3>
                    <p
                      className={`text-sm mt-1 ${
                        selectedTask?.task_id === task.task_id
                          ? 'text-white/80'
                          : 'text-gray-500'
                      }`}
                    >
                      {task.current_step}
                    </p>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation()
                      onDeleteTask(task.task_id)
                    }}
                    className={`ml-2 p-1 rounded hover:bg-red-100 ${
                      selectedTask?.task_id === task.task_id
                        ? 'text-white hover:text-red-600'
                        : 'text-gray-400 hover:text-red-600'
                    }`}
                  >
                    <svg
                      className="w-5 h-5"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"
                      />
                    </svg>
                  </button>
                </div>

                {/* 进度条 */}
                {task.status === 'processing' && (
                  <div className="mt-3">
                    <div className="w-full bg-white/20 rounded-full h-2">
                      <div
                        className="bg-white h-2 rounded-full transition-all duration-300"
                        style={{ width: `${task.progress}%` }}
                      />
                    </div>
                    <p className="text-xs mt-1 text-white/80">
                      {task.progress}%
                    </p>
                  </div>
                )}

                {/* 状态标签 */}
                <div className="mt-2">
                  <span
                    className={`inline-block px-2 py-1 text-xs rounded-full ${
                      selectedTask?.task_id === task.task_id
                        ? 'bg-white/20 text-white'
                        : getStatusColor(task.status)
                    }`}
                  >
                    {getStatusText(task.status)}
                  </span>
                </div>

                {/* 时间 */}
                <p
                  className={`text-xs mt-2 ${
                    selectedTask?.task_id === task.task_id
                      ? 'text-white/60'
                      : 'text-gray-400'
                  }`}
                >
                  {new Date(task.created_at).toLocaleString('zh-CN')}
                </p>
              </div>
            ))
          )}
        </div>
      </div>

      {/* 遮罩层（移动端） */}
      {isOpen && (
        <div
          className="lg:hidden fixed inset-0 bg-black/50 z-30"
          onClick={onToggle}
        />
      )}
    </>
  )
}
