import { Task } from '@/types'

interface TaskProgressProps {
  task: Task
}

export default function TaskProgress({ task }: TaskProgressProps) {
  // 根据模式定义不同的步骤
  const getSteps = () => {
    if (task.mode === 'inspiration') {
      return [
        { name: 'Stage 1: 概念设计', key: 'concept_design', progress: 15 },
        { name: 'Stage 3: 剧本撰写', key: 'script_writing', progress: 30 },
        { name: 'Stage 4: 情绪板生成', key: 'mood_board', progress: 45 },
        { name: 'Stage 5: 角色三视图', key: 'character_view', progress: 55 },
        { name: 'Stage 6: 关键帧生成', key: 'keyframes', progress: 70 },
        { name: 'Stage 7: 视频生成', key: 'video_generation', progress: 95 },
      ]
    } else if (task.mode === 'theme') {
      return [
        { name: '剧本生成', key: 'script_generation', progress: 20 },
        { name: '情绪板生成', key: 'mood_board', progress: 40 },
        { name: '角色三视图', key: 'character_view', progress: 50 },
        { name: '关键帧生成', key: 'keyframes', progress: 70 },
        { name: '视频生成', key: 'video_generation', progress: 95 },
      ]
    } else {
      return [
        { name: '剧本解析', key: 'script_parsing', progress: 15 },
        { name: '情绪板生成', key: 'mood_board', progress: 40 },
        { name: '角色三视图', key: 'character_view', progress: 50 },
        { name: '关键帧生成', key: 'keyframes', progress: 70 },
        { name: '视频生成', key: 'video_generation', progress: 95 },
      ]
    }
  }

  const steps = getSteps()

  const getCurrentStepIndex = () => {
    return steps.findIndex((step) => task.progress < step.progress)
  }

  const currentStepIndex = getCurrentStepIndex()

  const getStageStatus = (stageKey: string) => {
    if (task.stages_completed?.includes(stageKey)) {
      return 'completed'
    }
    if (task.current_stage === stageKey) {
      return 'current'
    }
    return 'pending'
  }

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      {/* 总体进度 */}
      <div className="bg-white rounded-lg shadow-sm p-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-lg font-semibold text-gray-900">生成进度</h3>
            <p className="text-sm text-gray-600">
              模式: {
                task.mode === 'inspiration' ? '💡 灵感模式' :
                task.mode === 'theme' ? '🎯 主题模式' :
                '📝 剧本模式'
              }
            </p>
          </div>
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
        
        {/* RAG/CRAG 状态 */}
        {(task.enable_rag || task.enable_crag) && (
          <div className="mt-3 flex gap-2">
            {task.enable_rag && (
              <span className="px-2 py-1 bg-blue-100 text-blue-800 text-xs rounded">
                RAG增强
              </span>
            )}
            {task.enable_crag && (
              <span className="px-2 py-1 bg-green-100 text-green-800 text-xs rounded">
                CRAG智能检索
              </span>
            )}
            {task.auto_approve && (
              <span className="px-2 py-1 bg-yellow-100 text-yellow-800 text-xs rounded">
                自动审核
              </span>
            )}
          </div>
        )}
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
      {task.concept_design && (
        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">
            💡 概念设计
          </h3>
          <div className="space-y-4">
            <div>
              <h4 className="text-sm font-medium text-gray-700">核心主题</h4>
              <p className="text-gray-900">{task.concept_design.core_theme}</p>
            </div>
            <div>
              <h4 className="text-sm font-medium text-gray-700">主题句</h4>
              <p className="text-gray-900">{task.concept_design.theme_statement}</p>
            </div>
            <div>
              <h4 className="text-sm font-medium text-gray-700">类型风格</h4>
              <div className="flex gap-2">
                <span className="px-2 py-1 bg-blue-100 text-blue-800 text-sm rounded">
                  {task.concept_design.genre}
                </span>
                <span className="px-2 py-1 bg-purple-100 text-purple-800 text-sm rounded">
                  {task.concept_design.tone}
                </span>
              </div>
            </div>
            {task.concept_design.characters.length > 0 && (
              <div>
                <h4 className="text-sm font-medium text-gray-700 mb-2">角色设定</h4>
                <div className="space-y-2">
                  {task.concept_design.characters.map((char, index) => (
                    <div key={index} className="bg-gray-50 rounded p-3">
                      <div className="font-medium">{char.name} ({char.role})</div>
                      <div className="text-sm text-gray-600">{char.description}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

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
            {task.script.has_character && ' • 包含主要角色'}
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
            {task.mood_board.visual_style_guide && (
              <div>
                <h4 className="text-sm font-medium text-gray-700 mb-2">
                  视觉风格指南
                </h4>
                <p className="text-sm text-gray-600">
                  {task.mood_board.visual_style_guide}
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {task.character_view && (
        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">
            🎭 角色三视图
          </h3>
          <div className="space-y-4">
            <p className="text-sm text-gray-600">
              {task.character_view.character_description}
            </p>
            {task.character_view.character_view_path && (
              <div className="bg-gray-50 rounded-lg p-4">
                <p className="text-sm text-gray-500">
                  三视图已生成: {task.character_view.character_view_path}
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
