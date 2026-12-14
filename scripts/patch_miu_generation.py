from pathlib import Path

p = Path("app/src/main/java/com/miu/studio/MainActivity.kt")
s = p.read_text()

def replace_once(old, new, label):
    global s
    count = s.count(old)
    if count != 1:
        raise SystemExit(f"Expected one insertion point for {label}, found {count}")
    s = s.replace(old, new, 1)

replace_once(
    "import kotlinx.coroutines.Dispatchers\n",
    "import kotlinx.coroutines.Dispatchers\nimport kotlinx.coroutines.delay\n",
    "coroutine delay import"
)
replace_once(
    '    var projectId by remember { mutableStateOf(prefs.getString("project_id", "") ?: "") }\n',
    '    var projectId by remember { mutableStateOf(prefs.getString("project_id", "") ?: "") }\n'
    '    var videoPrompt by remember { mutableStateOf("") }\n'
    '    var showGenerateConfirm by remember { mutableStateOf(false) }\n',
    "video prompt state"
)

anchor = '''                item {
                    Card(shape = RoundedCornerShape(18.dp)) {
                        Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Icon(Icons.Default.FolderOpen, null); Text("NHẬP VIDEO THÔNG MINH", fontWeight = FontWeight.Bold)
'''
card = '''                item {
                    Card(shape = RoundedCornerShape(18.dp)) {
                        Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Text("TẠO VIDEO AI BẰNG GOOGLE VEO", fontWeight = FontWeight.Bold)
                            Text("Nhập prompt để gửi yêu cầu tạo video trực tiếp tới máy chủ MIU. Đầu ra mặc định: dọc 9:16, 8 giây, có âm thanh.", style = MaterialTheme.typography.bodySmall)
                            OutlinedTextField(
                                value = videoPrompt,
                                onValueChange = { videoPrompt = it },
                                label = { Text("Mô tả video / prompt") },
                                modifier = Modifier.fillMaxWidth(),
                                minLines = 4
                            )
                            Button(
                                enabled = !busy && videoPrompt.isNotBlank(),
                                onClick = {
                                    when {
                                        baseUrl.contains("YOUR-MIU-SERVER") -> status = "Chưa cấu hình máy chủ MIU. Mở Cài đặt kết nối và nhập Backend URL HTTPS."
                                        projectId.isBlank() -> status = "Hãy tạo/đồng bộ dự án trước khi tạo video."
                                        else -> showGenerateConfirm = true
                                    }
                                },
                                modifier = Modifier.fillMaxWidth()
                            ) { Text("TẠO VIDEO") }
                        }
                    }
                }
''' + anchor
replace_once(anchor, card, "video generation card")

dialog_anchor = '''    if (showSettings) {
        AlertDialog(
'''
dialog = '''    if (showGenerateConfirm) {
        AlertDialog(
            onDismissRequest = { if (!busy) showGenerateConfirm = false },
            title = { Text("Xác nhận duyệt prompt và tạo video") },
            text = { Text("MIU sẽ ghi nhận xác nhận của bạn cho các bước phân tích, kịch bản, ảnh tham chiếu dạng văn bản và prompt video, sau đó gửi yêu cầu tới Google Veo.\\n\\n" + videoPrompt.take(700)) },
            confirmButton = {
                TextButton(enabled = !busy, onClick = {
                    showGenerateConfirm = false
                    generateVideo(context, baseUrl, apiKey, projectId, videoPrompt.trim(),
                        { status = it }, { busy = it }, scope)
                }) { Text("Duyệt và tạo") }
            },
            dismissButton = { TextButton(onClick = { showGenerateConfirm = false }) { Text("Quay lại") } }
        )
    }
''' + dialog_anchor
replace_once(dialog_anchor, dialog, "generation confirmation dialog")

helper_anchor = '''private fun partNumber(name: String): Int? {
'''
helper = '''private fun generateVideo(
    context: Context,
    baseUrl: String,
    apiKey: String,
    projectId: String,
    prompt: String,
    updateStatus: (String) -> Unit,
    loading: (Boolean) -> Unit,
    scope: kotlinx.coroutines.CoroutineScope
) {
    if (baseUrl.contains("YOUR-MIU-SERVER") || !baseUrl.startsWith("https://")) {
        updateStatus("Chưa có Backend URL HTTPS hợp lệ. Hãy cấu hình máy chủ MIU trong Cài đặt kết nối.")
        return
    }
    loading(true)
    scope.launch {
        try {
            val config = AppConfig(baseUrl.trim(), apiKey)
            val stages = listOf(
                Triple("product_analysis", "product_analysis", "Người dùng xác nhận tạo video từ prompt: " + prompt),
                Triple("script", "script", "Kịch bản video được người dùng xác nhận: " + prompt),
                Triple("reference_image", "reference_image", "Không dùng ảnh tham chiếu; yêu cầu tạo video từ văn bản."),
                Triple("video_prompt", "video_prompt", prompt)
            )
            val artifactIds = mutableMapOf<String, String>()
            for ((stage, kind, content) in stages) {
                val artifact = withContext(Dispatchers.IO) {
                    MiuHttp.request(
                        context, config, "POST", "/v1/projects/" + projectId + "/artifacts",
                        JSONObject().put("stage", stage).put("kind", kind).put("content", content)
                    )
                }
                val id = artifact.optString("id")
                if (id.isBlank()) throw IOException("Máy chủ không trả về mã nội dung cho bước " + stage)
                artifactIds[stage] = id
            }
            for (stage in stages.map { it.first }) {
                val id = artifactIds[stage] ?: throw IOException("Thiếu nội dung đã tạo: " + stage)
                withContext(Dispatchers.IO) {
                    MiuHttp.request(
                        context, config, "POST", "/v1/artifacts/" + id + "/approval",
                        JSONObject().put("action", "approve").put("note", "Người dùng đã xác nhận trong ứng dụng MIU Android.")
                    )
                }
            }
            updateStatus("Đã duyệt nội dung. Đang gửi yêu cầu tới Google Veo...")
            val job = withContext(Dispatchers.IO) {
                MiuHttp.request(
                    context, config, "POST", "/v1/projects/" + projectId + "/videos",
                    JSONObject()
                        .put("prompt_artifact_id", artifactIds["video_prompt"])
                        .put("aspect_ratio", "9:16")
                        .put("duration_seconds", 8)
                        .put("generate_audio", true)
                )
            }
            val jobId = job.optString("id")
            if (jobId.isBlank()) throw IOException("Máy chủ không trả về mã tác vụ tạo video.")
            updateStatus("Đã gửi yêu cầu tạo video. Mã tác vụ: " + jobId)
            for (attempt in 1..24) {
                delay(5000)
                val current = withContext(Dispatchers.IO) {
                    MiuHttp.request(context, config, "GET", "/v1/video-jobs/" + jobId)
                }
                when (current.optString("status")) {
                    "succeeded" -> {
                        updateStatus("Google Veo đã tạo xong video. Đường dẫn kết quả: " + current.optString("output_uri", "chưa có đường dẫn"))
                        return@launch
                    }
                    "failed" -> throw IOException(current.optString("error", "Google Veo báo tạo video thất bại."))
                    else -> updateStatus("Đang tạo video trên Google Veo (" + (attempt * 5) + " giây). Mã tác vụ: " + jobId)
                }
            }
            updateStatus("Yêu cầu vẫn đang xử lý trên máy chủ. Mã tác vụ: " + jobId + ". Mở lại ứng dụng và kiểm tra trạng thái sau.")
        } catch (e: Exception) {
            updateStatus("Tạo video chưa thành công: " + (e.message ?: "Lỗi không xác định"))
        } finally {
            loading(false)
        }
    }
}

''' + helper_anchor
replace_once(helper_anchor, helper, "generation request helper")

p.write_text(s)
print("MIU generation UI and Veo request flow patched.")
