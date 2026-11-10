$ErrorActionPreference = 'Stop'

$deckPath = (Resolve-Path (Join-Path $PSScriptRoot 'ga-slide.pptx')).Path
$backupPath = Join-Path $PSScriptRoot 'ga-slide_before_lightpath_study_update.pptx'

if (-not (Test-Path -LiteralPath $backupPath)) {
    Copy-Item -LiteralPath $deckPath -Destination $backupPath
}

function Get-Rgb([int]$r, [int]$g, [int]$b) {
    return $r + (256 * $g) + (65536 * $b)
}

$NAVY = Get-Rgb 20 33 61
$RED = Get-Rgb 193 18 47
$WHITE = Get-Rgb 255 255 255

function Add-TextBox {
    param(
        $Slide, [string]$Text,
        [single]$Left, [single]$Top, [single]$Width, [single]$Height,
        [single]$Size = 14, [bool]$Bold = $false, [int]$Color = $NAVY,
        [int]$Align = 1, [string]$Font = 'Aptos'
    )
    $shape = $Slide.Shapes.AddTextbox(1, $Left, $Top, $Width, $Height)
    $shape.TextFrame.MarginLeft = 0
    $shape.TextFrame.MarginRight = 0
    $shape.TextFrame.MarginTop = 0
    $shape.TextFrame.MarginBottom = 0
    $shape.TextFrame.WordWrap = -1
    $range = $shape.TextFrame.TextRange
    $range.Text = $Text
    $range.Font.Name = $Font
    $range.Font.Size = $Size
    $range.Font.Bold = $(if ($Bold) { -1 } else { 0 })
    $range.Font.Color.RGB = $Color
    $range.ParagraphFormat.Alignment = $Align
    return $shape
}

function Add-Rule {
    param($Slide, [single]$X1, [single]$Y1, [single]$X2, [single]$Y2, [int]$Color = $RED, [single]$Weight = 1.5)
    $line = $Slide.Shapes.AddLine($X1, $Y1, $X2, $Y2)
    $line.Line.ForeColor.RGB = $Color
    $line.Line.Weight = $Weight
    return $line
}

function Add-Card {
    param(
        $Slide, [single]$Left, [single]$Top, [single]$Width, [single]$Height,
        [string]$Title, [string]$Body, [int]$Accent = $NAVY,
        [single]$BodySize = 13.5
    )
    $box = $Slide.Shapes.AddShape(5, $Left, $Top, $Width, $Height)
    $box.Fill.ForeColor.RGB = $WHITE
    $box.Line.ForeColor.RGB = $Accent
    $box.Line.Weight = 1.5
    [void](Add-TextBox $Slide $Title ($Left + 16) ($Top + 12) ($Width - 32) 25 15 $true $Accent)
    [void](Add-Rule $Slide ($Left + 16) ($Top + 42) ($Left + $Width - 16) ($Top + 42) $Accent 1)
    [void](Add-TextBox $Slide $Body ($Left + 16) ($Top + 53) ($Width - 32) ($Height - 64) $BodySize $false $NAVY)
    return $box
}

function Add-Header {
    param($Slide, [string]$Section, [string]$Title, [int]$Page)
    $Slide.FollowMasterBackground = 0
    $Slide.Background.Fill.ForeColor.RGB = $WHITE
    [void](Add-TextBox $Slide $Section 42 20 500 16 10 $true $RED)
    [void](Add-TextBox $Slide $Title 42 39 875 42 28 $true $NAVY)
    [void](Add-TextBox $Slide 'IP-over-EON | GA strict-MBB' 42 517 300 12 8 $false $NAVY)
    [void](Add-TextBox $Slide ([string]$Page) 892 516 25 12 8 $false $NAVY 3)
}

function Set-Notes {
    param($Slide, [string]$Notes)
    $target = $null
    foreach ($shape in $Slide.NotesPage.Shapes) {
        try {
            if ($shape.PlaceholderFormat.Type -eq 2) { $target = $shape; break }
        } catch { }
    }
    if ($null -ne $target) {
        $target.TextFrame.TextRange.Text = $Notes
        $target.TextFrame.TextRange.Font.Name = 'Aptos'
        $target.TextFrame.TextRange.Font.Size = 12
    }
}

function Add-TableCell {
    param($Slide, [string]$Text, [single]$Left, [single]$Top, [single]$Width, [single]$Height,
          [single]$Size, [bool]$Bold, [int]$Color, [int]$Align = 1)
    $box = $Slide.Shapes.AddShape(1, $Left, $Top, $Width, $Height)
    $box.Fill.ForeColor.RGB = $WHITE
    $box.Line.ForeColor.RGB = $NAVY
    $box.Line.Weight = 0.6
    $box.TextFrame.MarginLeft = 5
    $box.TextFrame.MarginRight = 5
    $box.TextFrame.MarginTop = 4
    $box.TextFrame.MarginBottom = 2
    $box.TextFrame.TextRange.Text = $Text
    $box.TextFrame.TextRange.Font.Name = 'Aptos'
    $box.TextFrame.TextRange.Font.Size = $Size
    $box.TextFrame.TextRange.Font.Bold = $(if ($Bold) { -1 } else { 0 })
    $box.TextFrame.TextRange.Font.Color.RGB = $Color
    $box.TextFrame.TextRange.ParagraphFormat.Alignment = $Align
}

$ppt = New-Object -ComObject PowerPoint.Application
try {
    $presentation = $ppt.Presentations.Open($deckPath, $false, $false, $false)
    if ($presentation.Slides.Count -ne 35) {
        throw "Deck phải có đúng 35 slide trước khi cập nhật; hiện có $($presentation.Slides.Count)."
    }

    # Slide 36
    $s = $presentation.Slides.Add(36, 12)
    Add-Header $s 'GA LIGHTPATH STUDY — MỐC SO SÁNH' 'GA mới nhất khác GA cũ ở đâu?' 36
    $bodyOld = @'
• Khởi tạo chủ yếu bằng perturbation ngẫu nhiên quanh z⁰.

• Repair ép số lightpath trên mỗi IP arc về đúng ⌈load/C⌉.

• Crossover 2 điểm trên chuỗi demand; đổi nhóm lightpath theo IP arc.

• Mutation: 45% reroute đơn, 30% reroute nhiều demand, 15% optical, 10% kéo về z⁰.

• Diversity = 0,65 unique-ratio + 0,35 route-difference; dừng sau 2.000 generations.
'@
    [void](Add-Card $s 42 103 410 340 'GA cũ — trang 15–31' $bodyOld $NAVY 13.3)
    $bodyNew = @'
• Seed có hướng dẫn để sớm tìm cấu trúc có thể bỏ lightpath.

• Repair xét chữ ký baseline và ngân sách A+R; có thể giữ lightpath z⁰ dư.

• Mutation nhắm ngưỡng capacity + beam search phối hợp nhiều demand.

• Resource crossover theo nhóm demand dùng chung IP arc.

• Diversity tách routing/lightpath; budget full evaluations và dừng khi đạt cận L₀−ρ.
'@
    [void](Add-Card $s 508 103 410 340 'GA mới nhất — profile lightpath_beam' $bodyNew $RED 13.3)
    [void](Add-TextBox $s 'Giữ nguyên lõi: chromosome → strict spectrum/MBB → validator → feasibility-first rank' 80 463 800 24 15 $true $RED 2)
    $notes = @'
Trang này chốt lại đúng định nghĩa “GA cũ” trong phần trình bày: đó là GA được mô tả ở các trang 15–31 và trong file “# Lập plan nâng cấp GA EON.md”. Đây không phải profile GA_REFERENCE trong thí nghiệm mới.

Phần lõi toán học không thay đổi: chromosome vẫn gồm routing genes và lightpath genes; decoder vẫn gán phổ với strict make-before-break; validator vẫn kiểm capacity, spectrum và ngân sách tái cấu hình; rank vẫn ưu tiên feasibility rồi mới đến số lightpath.

Những thay đổi nằm ở chiến lược khám phá không gian nghiệm: cách tạo population, repair, mutation, crossover, diversity, accounting và điều kiện dừng. Các trang tiếp theo đi lần lượt qua từng thay đổi này.
'@
    Set-Notes $s $notes

    # Slide 37
    $s = $presentation.Slides.Add(37, 12)
    Add-Header $s 'GA LIGHTPATH STUDY — KHỞI TẠO & REPAIR' 'Từ perturbation ngẫu nhiên sang seed có mục tiêu' 37
    $bodyOld = @'
1 baseline đã repair

75% cá thể: đổi route của 1–4 demand
25% cá thể: đổi route của 2–12 demand

35% xác suất thực hiện optical mutation hai lần

repair → novelize
'@
    [void](Add-Card $s 42 102 410 300 'Cũ: tạo quần thể quanh z⁰' $bodyOld $NAVY 14)
    $bodyNew = @'
1 baseline nguyên gốc
5 seed từ lightpath-move
4 seed từ beam search
10 seed perturbation ngẫu nhiên

Tối đa 40 full evaluations cho seed search; thiếu seed thì điền bằng perturbation.
'@
    [void](Add-Card $s 508 102 410 300 'Mới: 20 cá thể có hướng dẫn' $bodyNew $RED 14)
    [void](Add-TextBox $s 'Repair cũ' 65 428 105 20 13 $true $NAVY)
    [void](Add-TextBox $s 'load → ⌈load/C⌉ → cắt mọi LP dư' 170 428 260 20 13 $false $NAVY)
    [void](Add-TextBox $s 'Repair mới' 510 428 110 20 13 $true $RED)
    [void](Add-TextBox $s 'signature z⁰ → A,R → khôi phục LP z⁰ nếu cần để A+R≤ρ' 620 428 290 38 13 $false $NAVY)
    [void](Add-TextBox $s 'Hệ quả: nghiệm mới có thể giữ lightpath baseline dư; “đúng bằng required[a]” không còn là invariant.' 95 479 770 22 12.5 $true $RED 2)
    $notes = @'
GA cũ dành phần lớn population ban đầu cho nhiễu ngẫu nhiên quanh baseline. Cách này tạo đa dạng nhưng không dùng thông tin “arc nào chỉ cần chuyển một ít tải là có thể bỏ một lightpath”.

GA mới vẫn giữ baseline và các cá thể ngẫu nhiên, nhưng dành chín vị trí cho seed có hướng dẫn: năm seed từ lightpath-move và bốn seed từ beam search. Chi phí tìm seed được tính vào budget, tối đa 40 full evaluations.

Repair cũng thay đổi quan trọng. Repair cũ tính tải, lấy required bằng ceiling(load/capacity), rồi ép số lightpath của mỗi arc về đúng required. Repair mới còn so sánh chữ ký allocation với z⁰ để tính A và R thực tế. Nếu xóa quá nhiều lightpath baseline làm vượt ngân sách tái cấu hình, nó khôi phục các lightpath z⁰ đã xóa khi khả thi.

Vì capacity là bất đẳng thức, giữ một lightpath baseline dư vẫn hợp lệ. Đây là lý do invariant cũ “số lightpath luôn đúng bằng required” không còn đúng trong GA mới.
'@
    Set-Notes $s $notes

    # Slide 38
    $s = $presentation.Slides.Add(38, 12)
    Add-Header $s 'GA STUDY — MUTATION' 'Lightpath-move: di chuyển đúng lượng tải qua ngưỡng' 38
    $steps = @(
        @('1', 'Tính load trên mỗi IP arc'),
        @('2', 'Xếp arc theo lượng tải cần chuyển để giảm 1 LP'),
        @('3', 'Xét ≤12 route thay thế trong candidate paths'),
        @('4', 'Cập nhật tải gia tăng và tính ΔN trên toàn mạng'),
        @('5', 'Repair → decode → strict validate candidate tốt nhất')
    )
    $y = 102
    foreach ($step in $steps) {
        [void](Add-TextBox $s $step[0] 58 $y 34 34 20 $true $RED 2)
        [void](Add-TextBox $s $step[1] 110 $y 510 34 15 $false $NAVY)
        if ($y -lt 330) { [void](Add-Rule $s 74 ($y + 31) 74 ($y + 49) $RED 1.5) }
        $y += 64
    }
    $bodyMix = @'
MỚI
50% lightpath-move
25% beam search
15% reroute ngẫu nhiên
5% optical
5% kéo về baseline

CŨ
45% reroute đơn
30% reroute nhiều demand
15% optical
10% kéo về baseline
'@
    [void](Add-Card $s 660 102 258 320 'Mutation mix' $bodyMix $RED 13.2)
    [void](Add-TextBox $s 'Điểm ΔN chỉ dùng để sàng lọc; chỉ nghiệm qua strict validator mới được công nhận.' 80 457 800 36 14 $true $RED 2)
    $notes = @'
Mutation cũ chọn demand và tuyến mới phần lớn theo ngẫu nhiên. Nó có thể tạo thay đổi hợp lệ, nhưng xác suất trúng đúng tổ hợp tải làm một arc vượt xuống dưới bội số capacity là thấp.

Lightpath-move bắt đầu từ mục tiêu trực tiếp hơn: tìm arc chỉ cần chuyển một lượng tải nhỏ để required giảm một đơn vị. Với mỗi arc, thuật toán xem demand nào đang đi qua đó và các candidate path thay thế. Nó chấm tối đa 12 đề xuất bằng thay đổi tổng số lightpath yêu cầu trên tất cả arc bị ảnh hưởng, không chỉ arc mục tiêu.

Tải được cập nhật gia tăng từ các demand vừa đổi để giảm chi phí. Tuy nhiên, điểm ΔN chỉ là surrogate. Candidate tốt nhất vẫn phải qua repair, decoder phổ strict-MBB và validator. Nếu vi phạm capacity, spectrum hoặc A+R≤ρ thì candidate bị loại.

Tỷ lệ operator mới dành 75% khối lượng mutation cho hai phép toán hướng trực tiếp vào giảm lightpath; GA cũ dành 75% cho reroute đơn/nhiều demand ngẫu nhiên.
'@
    Set-Notes $s $notes

    # Slide 39
    $s = $presentation.Slides.Add(39, 12)
    Add-Header $s 'GA STUDY — TÌM KIẾM PHỐI HỢP' 'Beam search cho phép nhiều bước mới bỏ được lightpath' 39
    [void](Add-TextBox $s 'Arc mục tiêu' 57 117 130 35 17 $true $RED 2)
    [void](Add-TextBox $s '≤ 8 demand liên quan' 223 117 185 35 17 $true $NAVY 2)
    [void](Add-TextBox $s 'Beam width = 4' 448 117 150 35 17 $true $RED 2)
    [void](Add-TextBox $s 'Depth ≤ 4' 638 117 120 35 17 $true $NAVY 2)
    [void](Add-TextBox $s '≤ 12 mở rộng / mức' 792 117 130 35 16 $true $RED 2)
    foreach ($x in @(190, 418, 608, 768)) { [void](Add-Rule $s $x 134 ($x + 24) 134 $RED 2) }
    $bodyOld = @'
Một reroute đơn có thể chưa làm load xuống dưới ngưỡng capacity.

Nếu chỉ giữ bước cải thiện ngay lập tức, chuỗi hai đến bốn thay đổi cần phối hợp sẽ bị cắt sớm.

Multi-reroute cũ tạo nhóm ngẫu nhiên, không giữ các trạng thái trung gian tốt nhất theo arc mục tiêu.
'@
    [void](Add-Card $s 42 198 410 230 'Vì sao GA cũ dễ bỏ lỡ?' $bodyOld $NAVY 14)
    $bodyNew = @'
Giữ tối đa 4 trạng thái hứa hẹn ở mỗi độ sâu.

Cho phép bước trung gian chưa giảm lightpath.

Đánh giá kết hợp thay đổi tải trên mọi arc; chỉ candidate cuối qua strict validation mới cập nhật incumbent.
'@
    [void](Add-Card $s 508 198 410 230 'Beam mới làm gì?' $bodyNew $RED 14)
    [void](Add-TextBox $s 'Khác biệt cốt lõi: phối hợp có định hướng, không phải chỉ tăng số lần mutation ngẫu nhiên.' 100 463 760 25 14.5 $true $RED 2)
    $notes = @'
Một lightpath chỉ biến mất khi tải trên arc đi qua một ngưỡng rời rạc. Có trường hợp phải chuyển hai, ba hoặc bốn demand thì required mới giảm. Bước thứ nhất có thể không cải thiện objective nên một local move tham lam sẽ bỏ cuộc.

Beam search mới chọn tối đa tám demand liên quan đến arc mục tiêu, tìm sâu tối đa bốn bước, giữ bốn trạng thái tốt nhất ở mỗi mức và xét tối đa 12 mở rộng mỗi mức. Vì vậy nó có thể đi qua trạng thái trung gian chưa giảm lightpath để đạt một thay đổi phối hợp ở mức sâu hơn.

Đây khác với multi-reroute cũ: operator cũ thay nhiều demand nhưng lựa chọn mang tính perturbation; beam mới có arc mục tiêu, surrogate toàn mạng và cơ chế giữ top-k trạng thái.

Beam search tốn CPU hơn, nhưng surrogate proposal không tự động trở thành full evaluation. Chỉ candidate được đưa qua decoder và validator mới tiêu một full evaluation và có quyền cập nhật incumbent.
'@
    Set-Notes $s $notes

    # Slide 40
    $s = $presentation.Slides.Add(40, 12)
    Add-Header $s 'GA LIGHTPATH STUDY — CẤU TRÚC KHÁC' 'Crossover, diversity và điều kiện dừng cũng được đổi' 40
    $rows = @(
        @('Crossover', '2 điểm trên chuỗi demand; đổi nhóm LP theo arc', 'Chọn arc tài nguyên; đổi nhóm ≤8 demand dùng chung arc'),
        @('Diversity', '0,65 unique ratio + 0,35 route difference', '0,7 routing Hamming + 0,3 multiset LP signature'),
        @('Vai trò unique', 'Thành phần chính của adaptive diversity', 'Chỉ là telemetry; không che routing đồng nhất'),
        @('Budget', '2.000 generations', '10.000 full eval pilot; 33.409 validation'),
        @('Dừng', 'Hết generation', 'Dừng sớm nếu feasible và L = L₀−ρ'),
        @('Accounting', 'Cache/history cơ bản', 'request, full eval, cache hit, validator, surrogate, checkpoint')
    )
    $x = @(42, 190, 535)
    $w = @(148, 345, 383)
    Add-TableCell $s 'Thành phần' $x[0] 102 $w[0] 38 12.5 $true $RED 2
    Add-TableCell $s 'GA cũ' $x[1] 102 $w[1] 38 12.5 $true $NAVY 2
    Add-TableCell $s 'GA mới nhất' $x[2] 102 $w[2] 38 12.5 $true $RED 2
    $y = 140
    foreach ($row in $rows) {
        Add-TableCell $s $row[0] $x[0] $y $w[0] 54 12 $true $NAVY
        Add-TableCell $s $row[1] $x[1] $y $w[1] 54 11.5 $false $NAVY
        Add-TableCell $s $row[2] $x[2] $y $w[2] 54 11.5 $false $NAVY
        $y += 54
    }
    [void](Add-TextBox $s 'Elitism, tournament size 3, strict decoder và feasibility-first rank vẫn được giữ.' 90 476 780 20 13 $true $RED 2)
    $notes = @'
Crossover cũ cắt chuỗi demand tại hai điểm. Crossover mới bắt đầu từ một IP arc mà bố hoặc mẹ đang dùng, gom tối đa tám demand cùng liên quan đến arc đó và trao đổi cả nhóm route. Nhờ vậy building block được định nghĩa theo tài nguyên mạng thay vì theo vị trí tình cờ trong mảng chromosome.

Diversity cũ phụ thuộc nhiều vào tỷ lệ genotype khác nhau. Nhiều chromosome có thể khác optical genes nhưng routing gần như giống nhau, làm unique ratio trông cao giả tạo. GA mới đo khoảng cách Hamming routing và khoảng cách multiset chữ ký lightpath, rồi dùng D = 0,7 D_routing + 0,3 D_lightpath. Unique ratio chỉ còn là metric chẩn đoán.

GA mới dùng ngân sách full evaluations để accounting rõ hơn. Cache hit không tiêu budget; surrogate proposals được đếm riêng. Pilot giới hạn 10.000 full evaluations, còn lượt validation dự kiến 33.409. Khi nghiệm feasible đạt cận L₀−ρ thì có thể dừng sớm và chứng nhận theo cận này.

Các phần không đổi gồm elitism, tournament selection, strict spectrum/MBB decoder, validator và feasibility-first rank.
'@
    Set-Notes $s $notes

    # Slide 41
    $s = $presentation.Slides.Add(41, 12)
    Add-Header $s 'GA LIGHTPATH STUDY — RANDOM-K-SHORTEST' 'Kết quả uniform và hotspot: cùng một GA, khác traffic' 41
    $headers = @('Traffic', 'Demand', 'L₀', 'GA mới', 'SA', 'GA − SA', 'Trạng thái GA')
    $widths = @(125, 85, 70, 100, 100, 100, 250)
    $left = 42
    for ($i=0; $i -lt $headers.Count; $i++) {
        Add-TableCell $s $headers[$i] $left 102 $widths[$i] 38 11.5 $true $(if ($i -eq 3 -or $i -eq 5) { $RED } else { $NAVY }) 2
        $left += $widths[$i]
    }
    $data = @(
        @('Uniform', '20', '55', '29,00', '51,67', '−22,67', 'gap tới cận = 9'),
        @('Uniform', '60', '117', '82,00', '110,67', '−28,67', 'đạt cận L₀−35'),
        @('Uniform', '100', '206', '171,00', '201,67', '−30,67', 'đạt cận L₀−35'),
        @('Hotspot', '20', '48', '29,00', '46,67', '−17,67', 'gap tới cận = 16'),
        @('Hotspot', '60', '135', '100,00', '129,33', '−29,33', 'đạt cận L₀−35'),
        @('Hotspot', '100', '225', '190,00', '220,33', '−30,33', 'đạt cận L₀−35')
    )
    $y = 140
    foreach ($row in $data) {
        $left = 42
        for ($i=0; $i -lt $row.Count; $i++) {
            $color = if ($i -eq 3 -or $i -eq 5) { $RED } else { $NAVY }
            Add-TableCell $s $row[$i] $left $y $widths[$i] 46 11.5 $(($i -eq 3) -or ($i -eq 5)) $color $(if ($i -eq 0 -or $i -eq 6) { 1 } else { 2 })
            $left += $widths[$i]
        }
        $y += 46
    }
    [void](Add-TextBox $s 'Trung bình 3 algorithm seeds • Số liệu pilot thực tế: C=80 Gbps, 70 slots, ρ=35' 70 442 820 22 13.5 $true $RED 2)
    [void](Add-TextBox $s 'Uniform và hotspot không dùng hai biến thể GA khác nhau: cả hai đều dùng profile lightpath_beam.' 85 475 790 22 13 $true $NAVY 2)
    $notes = @'
Hai ô random-k-shortest uniform và random-k-shortest hotspot trong comparison_lightpaths.png dùng cùng một thuật toán GA mới nhất, profile lightpath_beam. Điểm khác nhau chỉ là phân bố traffic: uniform phân bố cặp nguồn–đích đều hơn; hotspot có 60% demand hướng tới nhóm 20% node đích.

Bảng là trung bình ba algorithm seeds. Với uniform, GA ít hơn SA lần lượt 22,67; 28,67; và 30,67 lightpath ở 20, 60 và 100 demand. Với hotspot, mức giảm lần lượt là 17,67; 29,33 và 30,33.

Ở demand 60 và 100, GA đạt đúng cận L₀−35: nó loại 35 lightpath và không thêm lightpath mới. Khi đã đạt cận này, với ngân sách rho bằng 35, không nghiệm feasible nào có thể có ít lightpath hơn theo đẳng thức L=L₀+A−R và A+R≤rho.

Ở demand 20, GA chưa đạt cận dù dùng hết 10.000 full evaluations. Vì thế đây là kết quả heuristic, không phải chứng nhận tối ưu.

Lưu ý cấu hình thực đọc từ instance pilot là capacity 80 Gbps, 70 slots và rho 35. Metadata từng dự kiến 100/120/50 không khớp; không được trình bày bảng này như kết quả chính thức của cấu hình 100/120/50.
'@
    Set-Notes $s $notes

    # Slide 42
    $s = $presentation.Slides.Add(42, 12)
    Add-Header $s 'GA STUDY — GIẢI THÍCH KẾT QUẢ' 'GA dùng ngân sách tái cấu hình để tạo net removal lớn hơn' 42
    [void](Add-TextBox $s 'L = L₀ + A − R' 82 104 310 45 28 $true $RED 2)
    [void](Add-TextBox $s 'A + R ≤ 35' 568 104 310 45 28 $true $RED 2)
    $bodyGa = @'
R = 35, A = 0

Net removal = R − A = 35

Repair, mutation theo ngưỡng và beam search phối hợp route để tái sử dụng baseline, tránh thêm lightpath mới.

⇒ L = L₀ − 35: đạt cận.
'@
    [void](Add-Card $s 42 181 410 230 'GA mới — demand 60/100' $bodyGa $RED 15)
    $bodySa = @'
R ≈ 19,7–20,7
A ≈ 14,3–15,3

Distance vẫn gần 35, nhưng net removal chỉ khoảng 4–6.

Nhiều bước đơn lẻ dùng budget cho cả xóa và thêm, nên ít ngân sách còn lại để giảm L.
'@
    [void](Add-Card $s 508 181 410 230 'SA — trung bình các case này' $bodySa $NAVY 15)
    [void](Add-TextBox $s 'Khoảng cách không đến từ “GA đổi traffic”; nó đến từ cách GA phối hợp routing + allocation dưới cùng baseline.' 70 454 820 40 14 $true $RED 2)
    $notes = @'
Đẳng thức quan trọng là L bằng số lightpath baseline cộng số thêm A trừ số xóa R. Với A+R không vượt 35, cách dùng budget tốt nhất để giảm L là giữ A bằng 0 và tăng R đến 35.

Trong bốn case random-k-shortest ở demand 60 và 100, GA mới làm đúng điều đó: trung bình R=35 và A=0. Nó đạt L₀−35 và được chứng nhận bởi cận.

SA cũng thường dùng gần hết distance budget, nhưng một phần lớn là additions. Ví dụ uniform 100 có trung bình R khoảng 19,67 và A khoảng 15,33; net removal chỉ khoảng 4,34. Hotspot 100 có R khoảng 19,67 và A khoảng 15,00; net removal khoảng 4,67.

GA có lợi thế cấu trúc vì chromosome chứa đồng thời nhiều route, repair tái dựng allocation nhất quán, resource crossover giữ nhóm demand liên quan, còn lightpath-move và beam search chủ động tìm tổ hợp vượt qua ngưỡng capacity. SA biến đổi theo neighbor tuần tự nên dễ tiêu ngân sách cho các trạng thái phải thêm lightpath để duy trì feasibility.

Ở demand 60/100, GA đạt cận sau khoảng 140–192 full evaluations, cùng bậc với SA khoảng 162–187. Do đó khoảng cách lightpath ở các case này không thể giải thích đơn giản bằng việc GA có budget tối đa lớn hơn.
'@
    Set-Notes $s $notes

    # Slide 43
    $s = $presentation.Slides.Add(43, 12)
    Add-Header $s 'GA STUDY — CÁCH KẾT LUẬN' 'Điều đã chứng minh và điều chưa được chứng minh' 43
    $bodyCan = @'
• Cùng profile lightpath_beam thắng SA trên sáu điểm random-k-shortest theo trung bình 3 seed.

• Ở demand 60/100, GA đạt cận L₀−35 và dừng sớm; kết quả lightpath là tối ưu theo cận này.

• Cơ chế trực tiếp tạo lợi thế là net removal: GA dùng A=0, R=35; SA chia budget cho cả A và R.

• Uniform/hotspot chỉ khác traffic, không khác chiến thuật GA.
'@
    [void](Add-Card $s 42 103 410 320 'Có thể kết luận' $bodyCan $RED 13.4)
    $bodyCannot = @'
• Pilot không chạy lại đúng GA cũ ở trang 15–31; vì vậy chưa có so sánh số học GA mới–GA cũ.

• GA_REFERENCE trong CSV là profile complete của giai đoạn trước, không phải GA cũ trong plan.

• Trên random-k-shortest, GA mới và GA_REFERENCE: 0 thắng / 18 hòa / 0 thua ở mức seed.

• Demand 20 dùng đủ 10.000 eval; không phải equal-budget với SA.
'@
    [void](Add-Card $s 508 103 410 320 'Chưa thể kết luận' $bodyCannot $NAVY 13.4)
    [void](Add-TextBox $s 'Cảnh báo cấu hình: pilot thực tế 80 Gbps / 70 slots / ρ=35; cần tái tạo instance để công bố 100/120/50.' 65 454 830 42 14 $true $RED 2)
    $notes = @'
Trang cuối giúp tránh hai cách diễn giải quá mức.

Thứ nhất, kết quả đủ mạnh để nói GA mới thắng SA trên các instance random-k-shortest pilot đã chạy. Ở demand 60 và 100, chứng nhận cận cho phép gọi nghiệm GA là tối ưu theo cận L₀−rho.

Thứ hai, pilot không bao gồm một run của đúng GA cũ được mô tả ở trang 15–31. Vì vậy các trang 36–40 là so sánh kiến trúc, không phải bằng chứng thực nghiệm rằng từng operator mới tốt hơn GA cũ.

Tên GA_REFERENCE trong dữ liệu dễ gây nhầm. Nó là profile complete của vòng cải tiến trước, đã có nhiều cơ chế mà GA cũ không có. Trên 18 cặp seed thuộc random-k-shortest, lightpath_beam và GA_REFERENCE hòa hoàn toàn về số lightpath. Điều đó có nghĩa beam search chưa chứng minh thêm lợi ích lightpath trên chính bộ pilot này, dù kiến trúc của nó có mục tiêu rõ ràng hơn.

Thứ ba, demand 20 không equal-budget: GA dùng hết 10.000 full evaluations trong khi SA dùng khoảng 289–313. Vì vậy chỉ nên đọc đây là best-under-config, không phải so sánh hiệu quả mẫu bằng nhau.

Cuối cùng, instance thực tế mang C=80, slots=70, rho=35, trong khi manifest từng ghi 100/120/50. Trước khi dùng trong paper hoặc báo cáo chính thức, cần sửa nguồn cấu hình, tạo lại instance, strict-validate và chạy lại cả GA lẫn SA.
'@
    Set-Notes $s $notes

    $presentation.Save()
    $presentation.Close()
} finally {
    try { $ppt.Quit() } catch { }
    [System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($ppt) | Out-Null
}

Write-Output "Đã cập nhật: $deckPath"
Write-Output "Bản sao trước cập nhật: $backupPath"
