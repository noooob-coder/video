import { Task } from '@/types'

interface TaskProgressProps {
  task: Task
}

export default function TaskProgress({ task }: TaskProgressProps) {
  const steps = [
    { name: '生成剧本', key: 'script', progress: 10 },
    { name: '生成情绪板', key: 'mood_board', progress: 25 },
    { name: '生成关键帧', key: 'keyframes', progress: 45 },
    { name: '选择运镜', key: 'camera', progress: 65 },
    { name: '生成视频', key: 'video', progress: 95 },
  ]

  const getCurrentStepIndex = () => {
    return steps.findIndex((step) => task.progress < step.progress)
  }

  const currentStepIndex = getCurrentStepIndex()

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      {/* 总体进度 */}
      <div className="bg-white rounded-lg shadow-sm p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900">生成进度</h3>
          <span className="text-2xl font-bold text-primary">
            {task.progress}%
          </span>
        </div>

        {/* 进度条 */}
        <div className="w-full bg-gray-200 rounded-full h-3 mb-2">
          <div
            className="bg-primary h-3 rounded-full transition-all duration-500 ease-out"
            style={{ width: `${task.progress}%` }}
          />
        </div>

        <p className="text-sm text-gray-600">{task.current_step}</p>
      </div>

      {/* 步骤列表 */}
      <div className="bg-white rounded-lg shadow-sm p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-6">处理步骤</h3>

        <div className="space-y-4">
          {steps.map((step, index) => {
            const isCompleted = task.progress > step.progress
            const isCurrent = index === currentStepIndex
            const isPending = index > currentStepIndex

            return (
              <div key={step.key} className="flex items-start">
                {/* 状态图标 */}
                <div className="flex-shrink-0 mr-4">
                  {isCompleted ? (
                    <div className="w-8 h-8 bg-green-500 rounded-full flex items-center justify-center">
                      <svg
                        className="w-5 h-5 text-white"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                      >
                        <path
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          strokeWidth={2}
                          d="M5 13l4 4L19 7"
                        />
                      </svg>
                    </div>
                  ) : isCurrent ? (
                    <div className="w-8 h-8 bg-primary rounded-full flex items-center justify-center">
                      <div className="w-4 h-4 bg-white rounded-full animate-pulse" />
                    </div>
                  ) : (
                    <div className="w-8 h-8 bg-gray-200 rounded-full flex items-center justify-center">
                      <div className="w-3 h-3 bg-gray-400 rounded-full" />
                    </div>
                  )}
                </div>

                {/* 步骤信息 */}
                <div className="flex-1">
                  <h4
                    className={`font-medium ${
                      isCompleted
                        ? 'text-green-700'
                        : isCurrent
                        ? 'text-primary'
                        : 'text-gray-400'
                    }`}
                  >
                    {step.name}
                  </h4>
                  <p className="text-sm text-gray-500 mt-1">
                    {isCompleted
                      ? '已完成'
                      : isCurrent
                      ? '处理中...'
                      : '等待中'}
                  </p>
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* 中间结果预览 */}
      {task.script && (
        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">
            📝 剧本预览
          </h3>
          <div className="bg-gray-50 rounded-lg p-4 max-h-60 overflow-y-auto">
            <pre className="text-sm text-gray-700 whitespace-pre-wrap">
              {task.script.content}
            </pre>
          </div>
          <p className="text-sm text-gray-500 mt-2">
            共 {task.script.scenes.length} 个场景
          </p>
        </div>
      )}

      {task.mood_board && (
        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">
            🎨 情绪板
          </h3>
          <div className="space-y-4">
            <div>
              <h4 className="text-sm font-medium text-gray-700 mb-2">
                色彩方案
              </h4>
              <div className="flex gap-2">
                {task.mood_board.color_palette.map((color, index) => (
                  <div
                    key={index}
                    className="w-12 h-12 rounded-lg border border-gray-200"
                    style={{ backgroundColor: color }}
                    title={color}
                  />
                ))}
              </div>
            </div>
            <div>
              <h4 className="text-sm font-medium text-gray-700 mb-2">
                风格关键词
              </h4>
              <div className="flex flex-wrap gap-2">
                {task.mood_board.style_keywords.map((keyword, index) => (
                  <span
                    key={index}
                    className="px-3 py-1 bg-primary/10 text-primary rounded-full text-sm"
                  >
                    {keyword}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
