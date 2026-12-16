# Translation dictionary for Vertex Group Merger addon
# Format: {locale: {(context, message): translation, ...}, ...}

translations_dict = {
    "ja_JP": {
        # Operator labels and descriptions
        ("*", "Merge selected vertex groups into specified target group"): "選択した頂点グループを指定したマージ先グループにマージ",
        ("*", "Merge Vertex Groups"): "頂点グループをマージ",
        ("Operator", "Merge Vertex Groups"): "頂点グループをマージ",
        
        # Property labels and descriptions
        ("*", "Target Group"): "マージ先グループ",
        ("*", "Selected groups will be merged into this group"): "選択した頂点グループはこのグループにマージされます",
        ("*", "Maintain Total Weight ≤ 1.0"): "合計ウェイトを1.0以下に維持",
        ("*", "Adjust merged weights so total does not exceed 1.0"): "マージ後のウェイトの合計が1.0を超えないように調整",
        ("*", "Keep Source Groups"): "マージ元グループを保持",
        ("*", "Keep source groups after merging (do not delete them)"): "マージ後もマージ元グループを保持（削除しない）",
        ("*", "Operation Mode"): "操作モード",
        ("*", "How to merge vertex groups"): "頂点グループのマージ方法",
        ("*", "Add"): "加算",
        ("*", "Add source groups to target"): "マージ元グループのウェイトをマージ先に加算",
        ("*", "Subtract"): "減算",
        ("*", "Subtract source groups from target (vertices with zero weight will be removed)"): "マージ元グループのウェイトをマージ先から減算（ウェイトがゼロになった頂点は削除されます）",

        # Panel UI strings
        ("*", "Select a mesh object with vertex groups"): "頂点グループを持つメッシュオブジェクトを選択してください",
        # Kept short: shares the header row with the select-all checkbox and the count
        ("*", "Select Source Groups"): "マージ元グループ",
        ("*", "{count} selected"): "{count}個選択中",
        ("*", "Search"): "検索",
        ("*", "Show only source groups whose name contains this text"): "名前にこの文字列を含むマージ元グループだけを表示",
        ("*", "Merge Selected Groups"): "選択した頂点グループをマージ",
        ("*", "Switch to Weight Paint Mode"): "ウェイトペイントモードに切り替え",
        
        # Error messages
        ("*", "Target group not found"): "マージ先グループが見つかりません",
        ("*", "No source groups selected"): "マージ元グループが選択されていません",
        ("*", "The source group list is out of date. Open the Vertex Group Merger panel in the sidebar to refresh it"): "マージ元グループの一覧が最新ではありません。サイドバーで Vertex Group Merger パネルを開くと更新されます",
        # Add target vertex group operator
        ("*", "Add a new vertex group and set it as the merge target"): "新しい頂点グループを追加してマージ先に設定",
        ("*", "Add Target Vertex Group"): "マージ先頂点グループを追加",
        ("Operator", "Add Target Vertex Group"): "マージ先頂点グループを追加",
        ("*", "Name of the new vertex group"): "新しい頂点グループの名前",
        # Checkbox in the source list (tooltip of VertexGroupItem.use)
        ("*", "Merge this group into the target (Shift+Click: apply to the range from the previously clicked group, drag: toggle several groups)"): "このグループをマージ先にマージ（Shift+クリック：前回クリックしたグループからの範囲にまとめて適用、ドラッグ：複数のグループをまとめて切り替え）",
        # Toggle all source groups operator (header checkbox above the list)
        ("*", "Select all shown source groups, or clear all selections if any group is selected"): "表示中のマージ元グループをすべて選択（選択中のグループがあるときはすべて解除）",
        ("*", "Clear all source group selections (including groups hidden by the search)"): "マージ元グループの選択をすべて解除（検索で非表示のグループも含む）",
        ("*", "Select all source groups shown in the list"): "一覧に表示中のマージ元グループをすべて選択",
        ("*", "Toggle All Source Groups"): "マージ元グループをすべて選択／解除",
        ("Operator", "Toggle All Source Groups"): "マージ元グループをすべて選択／解除",

        # Success messages (complete sentences with placeholders)
        ("*", "Groups {source} merged into {target}"): "{source}を{target}にマージしました",
        ("*", "Groups {source} subtracted from {target}"): "{source}を{target}から減算しました",
        ("*", "{count} vertices removed with zero weight"): "{count}個の頂点がウェイトゼロで削除されました",
        ("*", "(source groups kept)"): "（マージ元グループは保持されました）",
    }
}