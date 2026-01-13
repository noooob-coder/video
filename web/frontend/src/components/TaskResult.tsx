import { Task } from '@/types'

interface TaskResultProps {
  task: Task
}

export default function TaskResult({ task }: TaskResultProps) {
  return (
    <div className="max-w-6xl mx-auto space-y-8">
      {/* 最终视频 */}
      {task.result && (
        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-2xl font-bold text-gray-900 mb-6">
            🎬 最终视频
          </h3>
          <div className="aspect-video bg-black rounded-lg overflow-hidden mb-4">
            <video
              controls
              preload="metadata"
              className="w-full h-full"
              src={task.result.video_url}
              onError={(e) => {
                console.error('视频加载错误:', e)
                console.log('视频URL:', task.result.video_url)
              }}
              onLoadStart={() => console.log('开始加载视频')}
              onCanPlay={() => console.log('视频可以播放')}
            >
              <source src={task.result.video_url} type="video/mp4" />
              您的浏览器不支持视频播放
            </video>
          </div>
          <div className="flex gap-4">
            <a
              href={task.result.video_url}
              download
              className="px-6 py-3 bg-primary text-white rounded-lg font-medium hover:bg-primary/90 transition-colors"
            >
              下载视频
            </a>
            <button
              onClick={() => {
                if (navigator.share) {
                  navigator.share({
                    title: task.theme,
                    text: '查看我用AI生成的视频',
                    url: window.location.href,
                  })
                }
              }}
              className="px-6 py-3 bg-gray-100 text-gray-700 rounded-lg font-medium hover:bg-gray-200 transition-colors"
            >
              分享
            </button>
          </div>
        </div>
      )}

      {/* 剧本 */}
      {task.script && (
        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-xl font-bold text-gray-900 mb-4">📝 剧本</h3>
          <div className="bg-gray-50 rounded-lg p-4">
            <pre className="text-sm text-gray-700 whitespace-pre-wrap">
              {task.script.content}
            </pre>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            {task.script.scenes.map((scene, index) => (
              <span
                key={index}
                className="px-3 py-1 bg-blue-100 text-blue-800 rounded-full text-sm"
              >
                场景 {index + 1}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* 情绪板 */}
      {task.mood_board && (
        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-xl font-bold text-gray-900 mb-4">🎨 情绪板</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <h4 className="font-medium text-gray-700 mb-3">色彩方案</h4>
              <div className="flex gap-3">
                {task.mood_board.color_palette.map((color, index) => (
                  <div key={index} className="text-center">
                    <div
                      className="w-16 h-16 rounded-lg border border-gray-200 shadow-sm"
                      style={{ backgroundColor: color }}
                    />
                    <p className="text-xs text-gray-500 mt-1">{color}</p>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <h4 className="font-medium text-gray-700 mb-3">风格关键词</h4>
              <div className="flex flex-wrap gap-2">
                {task.mood_board.style_keywords.map((keyword, index) => (
                  <span
                    key={index}
                    className="px-4 py-2 bg-purple-100 text-purple-800 rounded-lg text-sm font-medium"
                  >
                    {keyword}
                  </span>
                ))}
              </div>
            </div>
          </div>
          {task.mood_board.mood_images.length > 0 && (
            <div className="mt-6">
              <h4 className="font-medium text-gray-700 mb-3">参考图像</h4>
              <div className="grid grid-cols-3 gap-4">
                {task.mood_board.mood_images.map((image, index) => (
                  <img
                    key={index}
                    src={`/api/files/${image.split('/').pop()}`}
                    alt={`情绪板 ${index + 1}`}
                    className="w-full h-40 object-cover rounded-lg"
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* 关键帧 */}
      {task.keyframes && task.keyframes.length > 0 && (
        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-xl font-bold text-gray-900 mb-4">🖼️ 关键帧</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {task.keyframes.map((keyframe, index) => (
              <div
                key={index}
                className="border border-gray-200 rounded-lg overflow-hidden"
              >
                {keyframe.image_path && (
                  <img
                    src={`/api/files/${keyframe.image_path.split('/').pop()}`}
                    alt={`关键帧 ${index + 1}`}
                    className="w-full h-48 object-cover"
                  />
                )}
                <div className="p-4">
                  <h4 className="font-medium text-gray-900 mb-2">
                    关键帧 {keyframe.scene_index + 1}
                  </h4>
                  <p className="text-sm text-gray-600">
                    {keyframe.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
