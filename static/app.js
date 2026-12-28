document.addEventListener("DOMContentLoaded", () => {
    const menuToggle = document.querySelector(".menu-toggle");
    const sidebar = document.querySelector(".sidebar");
    const sidebarClose = document.querySelector(".sidebar-close");
    if (menuToggle && sidebar) {
        const mobileNav = window.matchMedia("(max-width: 800px)");
        const restoreSidebarPreference = () => {
            document.body.classList.toggle(
                "sidebar-collapsed",
                !mobileNav.matches && localStorage.getItem("datapulse-sidebar-collapsed") === "true"
            );
            menuToggle.setAttribute(
                "aria-expanded",
                String(!mobileNav.matches && !document.body.classList.contains("sidebar-collapsed"))
            );
        };
        restoreSidebarPreference();
        menuToggle.addEventListener("click", () => {
            if (mobileNav.matches) {
                const isOpen = sidebar.classList.toggle("open");
                menuToggle.setAttribute("aria-expanded", String(isOpen));
            } else {
                const isCollapsed = document.body.classList.toggle("sidebar-collapsed");
                localStorage.setItem("datapulse-sidebar-collapsed", String(isCollapsed));
                menuToggle.setAttribute("aria-expanded", String(!isCollapsed));
            }
        });
        mobileNav.addEventListener("change", () => {
            sidebar.classList.remove("open");
            menuToggle.setAttribute("aria-expanded", "false");
            restoreSidebarPreference();
        });
        document.addEventListener("click", event => {
            if (mobileNav.matches && sidebar.classList.contains("open") &&
                !sidebar.contains(event.target) && !menuToggle.contains(event.target)) {
                sidebar.classList.remove("open");
                menuToggle.setAttribute("aria-expanded", "false");
            }
        });
        if (sidebarClose) {
            sidebarClose.addEventListener("click", () => {
                sidebar.classList.remove("open");
                menuToggle.setAttribute("aria-expanded", "false");
            });
        }
        document.addEventListener("keydown", event => {
            if (event.key === "Escape" && mobileNav.matches && sidebar.classList.contains("open")) {
                sidebar.classList.remove("open");
                menuToggle.setAttribute("aria-expanded", "false");
                menuToggle.focus();
            }
        });
    }

    const globalSearch = document.getElementById("globalSearch");
    const searchResults = document.getElementById("globalSearchResults");
    if (globalSearch && searchResults) {
        let searchTimer;
        const hideResults = () => {
            searchResults.hidden = true;
            globalSearch.setAttribute("aria-expanded", "false");
        };
        const showMessage = message => {
            searchResults.replaceChildren();
            const status = document.createElement("div");
            status.className = "global-search-message";
            status.setAttribute("role", "status");
            status.textContent = message;
            searchResults.appendChild(status);
            searchResults.hidden = false;
            globalSearch.setAttribute("aria-expanded", "true");
        };

        globalSearch.addEventListener("input", () => {
            window.clearTimeout(searchTimer);
            const query = globalSearch.value.trim();
            if (query.length < 2) {
                hideResults();
                return;
            }
            showMessage("Searching datasets…");
            searchTimer = window.setTimeout(async () => {
                try {
                    const response = await fetch(`/search?q=${encodeURIComponent(query)}`, {
                        headers: {"Accept": "application/json"}
                    });
                    if (!response.ok) throw new Error(`Search failed (${response.status})`);
                    const data = await response.json();
                    searchResults.replaceChildren();
                    if (!data.results.length) {
                        showMessage("No matching datasets found.");
                        return;
                    }
                    data.results.forEach(result => {
                        const link = document.createElement("a");
                        link.className = "global-search-result";
                        link.href = result.url;
                        link.setAttribute("role", "option");
                        const icon = document.createElement("span");
                        icon.className = "global-search-result-icon";
                        icon.innerHTML = '<i class="fa-solid fa-table"></i>';
                        const text = document.createElement("span");
                        text.className = "global-search-result-text";
                        const name = document.createElement("strong");
                        name.textContent = result.name;
                        const details = document.createElement("small");
                        details.textContent = result.details;
                        text.append(name, details);
                        link.append(icon, text);
                        searchResults.appendChild(link);
                    });
                    searchResults.hidden = false;
                    globalSearch.setAttribute("aria-expanded", "true");
                } catch (error) {
                    showMessage("Search is temporarily unavailable. Try again.");
                }
            }, 180);
        });
        globalSearch.addEventListener("keydown", event => {
            if (event.key === "Escape") hideResults();
            if (event.key === "ArrowDown" && !searchResults.hidden) {
                const firstResult = searchResults.querySelector("a");
                if (firstResult) {
                    event.preventDefault();
                    firstResult.focus();
                }
            }
            if (event.key === "Enter" && !searchResults.hidden) {
                const firstResult = searchResults.querySelector("a");
                if (firstResult) {
                    event.preventDefault();
                    window.location.href = firstResult.href;
                }
            }
        });
        document.addEventListener("click", event => {
            if (!searchResults.contains(event.target) && !globalSearch.contains(event.target)) hideResults();
        });
        document.addEventListener("keydown", event => {
            if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
                event.preventDefault();
                globalSearch.focus();
            }
        });
    }

    document.addEventListener("click", event => {
        document.querySelectorAll(".dataset-actions[open]").forEach(menu => {
            if (!menu.contains(event.target)) menu.removeAttribute("open");
        });
    });
    document.addEventListener("keydown", event => {
        if (event.key === "Escape") {
            document.querySelectorAll(".dataset-actions[open]").forEach(menu => menu.removeAttribute("open"));
        }
    });

    const themeToggle = document.querySelector(".theme-toggle");
    if (themeToggle) {
        themeToggle.addEventListener("click", () => {
            const html = document.documentElement;
            const next = html.dataset.theme === "dark" ? "light" : "dark";
            html.dataset.theme = next;
            themeToggle.innerHTML = next === "dark"
                ? '<i class="fa-solid fa-sun"></i>'
                : '<i class="fa-solid fa-moon"></i>';
            fetch("/settings", {
                method: "POST",
                headers: {"Content-Type": "application/x-www-form-urlencoded"},
                body: "theme=" + next + "&csrf_token=" + encodeURIComponent(document.querySelector('meta[name=csrf-token]')?.content || "")
            }).catch(() => {});
        });
    }

    if (window.dashboardData && typeof Chart !== "undefined") {
        const dashboard = window.dashboardData;
        const axisColor = getComputedStyle(document.documentElement).getPropertyValue("--muted").trim() || "#738097";
        const gridColor = getComputedStyle(document.documentElement).getPropertyValue("--border").trim() || "#e6eaf0";
        const commonOptions = {
            responsive: true,
            maintainAspectRatio: false,
            animation: {duration: 650, easing: "easeOutQuart"},
            plugins: {
                legend: {display: false},
                tooltip: {backgroundColor: "#172033", padding: 11, cornerRadius: 8, titleFont: {family: "Inter"}, bodyFont: {family: "Inter"}}
            }
        };
        const chart = (id, config) => {
            const canvas = document.getElementById(id);
            if (canvas) new Chart(canvas, config);
        };

        chart("qualityTrendChart", {
            type: "line",
            data: {
                labels: dashboard.qualityTrend.labels,
                datasets: [{
                    label: "Quality score",
                    data: dashboard.qualityTrend.values,
                    borderColor: "#2563eb",
                    backgroundColor: (context) => {
                        const area = context.chart.chartArea;
                        if (!area) return "rgba(37,99,235,.10)";
                        const gradient = context.chart.ctx.createLinearGradient(0, area.top, 0, area.bottom);
                        gradient.addColorStop(0, "rgba(37,99,235,.22)");
                        gradient.addColorStop(1, "rgba(37,99,235,0)");
                        return gradient;
                    },
                    fill: true,
                    tension: .38,
                    borderWidth: 2.5,
                    pointRadius: 3,
                    pointHoverRadius: 6,
                    pointBackgroundColor: "#fff",
                    pointBorderColor: "#2563eb",
                    pointBorderWidth: 2
                }]
            },
            options: {
                ...commonOptions,
                scales: {
                    y: {min: 0, max: 100, ticks: {stepSize: 20, color: axisColor, font: {size: 10}}, grid: {color: gridColor, drawBorder: false}},
                    x: {ticks: {color: axisColor, maxRotation: 0, font: {size: 10}}, grid: {display: false}}
                }
            }
        });

        chart("qualityDistributionChart", {
            type: "doughnut",
            data: {
                labels: ["Healthy", "Review", "Critical"],
                datasets: [{data: [dashboard.qualityDistribution.healthy, dashboard.qualityDistribution.attention, dashboard.qualityDistribution.critical], backgroundColor: ["#10b981", "#f59e0b", "#f43f5e"], borderColor: "#fff", borderWidth: 4, hoverOffset: 5}]
            },
            options: {...commonOptions, cutout: "74%", plugins: {...commonOptions.plugins, tooltip: {...commonOptions.plugins.tooltip, callbacks: {label: item => ` ${item.label}: ${item.raw}`}}}}
        });

        chart("missingAnalysisChart", {
            type: "bar",
            data: {labels: dashboard.missingAnalysis.labels, datasets: [{label: "Missing values", data: dashboard.missingAnalysis.values, backgroundColor: "#06b6d4", hoverBackgroundColor: "#0891b2", borderRadius: 5, maxBarThickness: 26}]},
            options: {
                ...commonOptions,
                indexAxis: "y",
                scales: {
                    x: {beginAtZero: true, ticks: {precision: 0, color: axisColor, font: {size: 10}}, grid: {color: gridColor, drawBorder: false}},
                    y: {ticks: {color: axisColor, font: {size: 10}}, grid: {display: false}}
                }
            }
        });

        chart("datasetDistributionChart", {
            type: "doughnut",
            data: {labels: dashboard.datasetDistribution.labels, datasets: [{data: dashboard.datasetDistribution.values, backgroundColor: ["#2563eb", "#06b6d4", "#8b5cf6"], borderColor: "#fff", borderWidth: 4, hoverOffset: 5}]},
            options: {...commonOptions, cutout: "68%", plugins: {...commonOptions.plugins, legend: {display: true, position: "bottom", labels: {usePointStyle: true, pointStyle: "circle", boxWidth: 7, padding: 15, color: axisColor, font: {size: 10}}}}}
        });

        chart("activityChart", {
            type: "line",
            data: {
                labels: dashboard.activityTrend.labels,
                datasets: [
                    {label: "Dataset uploads", data: dashboard.activityTrend.uploads, borderColor: "#2563eb", backgroundColor: "#2563eb", tension: .3, pointRadius: 2, borderWidth: 2},
                    {label: "Cleaning operations", data: dashboard.activityTrend.cleaningOperations, borderColor: "#06b6d4", backgroundColor: "#06b6d4", tension: .3, pointRadius: 2, borderWidth: 2}
                ]
            },
            options: {
                ...commonOptions,
                plugins: {...commonOptions.plugins, legend: {display: true, position: "bottom", labels: {usePointStyle: true, pointStyle: "circle", boxWidth: 7, padding: 12, color: axisColor, font: {size: 9}}}},
                scales: {
                    y: {beginAtZero: true, ticks: {precision: 0, color: axisColor, font: {size: 10}}, grid: {color: gridColor, drawBorder: false}},
                    x: {ticks: {color: axisColor, maxRotation: 0, font: {size: 9}}, grid: {display: false}}
                }
            }
        });

        chart("anomalySummaryChart", {
            type: "bar",
            data: {labels: dashboard.anomalySummary.labels, datasets: [{label: "Anomalies detected", data: dashboard.anomalySummary.values, backgroundColor: "#8b5cf6", hoverBackgroundColor: "#7c3aed", borderRadius: 5, maxBarThickness: 26}]},
            options: {
                ...commonOptions,
                indexAxis: "y",
                scales: {
                    x: {beginAtZero: true, ticks: {precision: 0, color: axisColor, font: {size: 10}}, grid: {color: gridColor, drawBorder: false}},
                    y: {ticks: {color: axisColor, font: {size: 10}}, grid: {display: false}}
                }
            }
        });
    }

    const datasetTable = document.getElementById("datasetTable");
    if (datasetTable) {
        const body = document.getElementById("datasetTableBody");
        const search = document.getElementById("datasetSearch");
        const pageInfo = document.querySelector("#tablePageInfo b");
        const previous = document.getElementById("tablePrev");
        const next = document.getElementById("tableNext");
        const pageSize = 6;
        let currentPage = 1;
        let sortKey = "date";
        let sortDirection = "desc";
        let rows = Array.from(body.querySelectorAll("tr[data-name]"));
        if (!rows.length) return;

        const renderRows = () => {
            const query = search.value.trim().toLowerCase();
            const filtered = rows.filter(row => row.dataset.name.includes(query));
            const getValue = row => sortKey === "name" ? row.dataset.name : Number(row.dataset[sortKey]);
            filtered.sort((left, right) => {
                const a = getValue(left);
                const b = getValue(right);
                const comparison = typeof a === "string" ? a.localeCompare(b) : a - b;
                return sortDirection === "asc" ? comparison : -comparison;
            });

            const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize));
            currentPage = Math.min(currentPage, pageCount);
            const start = (currentPage - 1) * pageSize;
            rows.forEach(row => { row.hidden = true; });
            filtered.slice(start, start + pageSize).forEach(row => {
                row.hidden = false;
                body.appendChild(row);
            });
            if (pageInfo) pageInfo.textContent = filtered.length ? `${start + 1}–${Math.min(start + pageSize, filtered.length)} of ${filtered.length}` : "0 of 0";
            if (previous) previous.disabled = currentPage <= 1;
            if (next) next.disabled = currentPage >= pageCount;
            const emptyRow = body.querySelector(".search-empty");
            if (!filtered.length && !emptyRow) {
                const noMatches = document.createElement("tr");
                noMatches.className = "search-empty";
                noMatches.innerHTML = '<td colspan="7" class="empty">No datasets match your search.</td>';
                body.appendChild(noMatches);
            } else if (filtered.length && emptyRow) {
                emptyRow.remove();
            }
        };

        if (search) search.addEventListener("input", () => { currentPage = 1; renderRows(); });
        if (previous) previous.addEventListener("click", () => { currentPage -= 1; renderRows(); });
        if (next) next.addEventListener("click", () => { currentPage += 1; renderRows(); });
        document.querySelectorAll(".sort-button").forEach(button => {
            button.addEventListener("click", () => {
                const requested = button.dataset.sort;
                sortDirection = sortKey === requested && sortDirection === "asc" ? "desc" : "asc";
                sortKey = requested;
                currentPage = 1;
                document.querySelectorAll(".sort-button").forEach(item => item.classList.remove("sorted"));
                button.classList.add("sorted");
                renderRows();
            });
        });
        renderRows();
    }

    if (window.cleaningComparison) {
        const comparison = window.cleaningComparison;
        const chartDefaults = {
            responsive: true,
            maintainAspectRatio: false,
            animation: {duration: 800, easing: "easeOutQuart"},
            plugins: {legend: {display: false}, tooltip: {backgroundColor: "#172033", padding: 10, cornerRadius: 8}}
        };

        if (document.getElementById("qualityComparisonChart")) {
            new Chart(document.getElementById("qualityComparisonChart"), {
                type: "bar",
                data: {
                    labels: ["Data quality score"],
                    datasets: [
                        {label: "Before", data: [comparison.qualityBefore], backgroundColor: "#cbd5e1", borderRadius: 8, barThickness: 52},
                        {label: "After", data: [comparison.qualityAfter], backgroundColor: "#4f46e5", borderRadius: 8, barThickness: 52}
                    ]
                },
                options: {...chartDefaults, scales: {y: {beginAtZero: true, max: 100, grid: {color: "#eef2f7"}, ticks: {stepSize: 20}}, x: {grid: {display: false}}}}
            });
        }

        if (document.getElementById("missingComparisonChart")) {
            new Chart(document.getElementById("missingComparisonChart"), {
                type: "bar",
                data: {labels: ["Before", "After"], datasets: [{data: [comparison.missingBefore, comparison.missingAfter], backgroundColor: ["#f59e0b", "#10b981"], borderRadius: 7, barThickness: 34}]},
                options: {...chartDefaults, scales: {y: {beginAtZero: true, grid: {color: "#eef2f7"}}, x: {grid: {display: false}}}}
            });
        }

        if (document.getElementById("duplicateComparisonChart")) {
            new Chart(document.getElementById("duplicateComparisonChart"), {
                type: "bar",
                data: {labels: ["Before", "After"], datasets: [{data: [comparison.duplicateBefore, comparison.duplicateAfter], backgroundColor: ["#f43f5e", "#10b981"], borderRadius: 7, barThickness: 34}]},
                options: {...chartDefaults, scales: {y: {beginAtZero: true, grid: {color: "#eef2f7"}}, x: {grid: {display: false}}}}
            });
        }
    }

    const downloadButton = document.getElementById("cleanDownloadButton");
    const downloadToast = document.getElementById("downloadToast");
    if (downloadButton && downloadToast) {
        downloadButton.addEventListener("click", () => {
            downloadToast.classList.add("show");
            window.clearTimeout(window.cleanPulseTimer);
            window.cleanPulseTimer = window.setTimeout(() => downloadToast.classList.remove("show"), 4500);
        });
        downloadToast.querySelector("button").addEventListener("click", () => downloadToast.classList.remove("show"));
    }

    const dropzone = document.querySelector(".dropzone");
    const fileInput = document.querySelector("#dataset-file");
    if (dropzone && fileInput) {
        ["dragenter","dragover"].forEach(name => dropzone.addEventListener(name, event => { event.preventDefault(); dropzone.classList.add("dragging"); }));
        ["dragleave","drop"].forEach(name => dropzone.addEventListener(name, event => { event.preventDefault(); dropzone.classList.remove("dragging"); }));
        dropzone.addEventListener("drop", event => {
            if (event.dataTransfer.files.length) {
                fileInput.files = event.dataTransfer.files;
                dropzone.querySelector("strong").textContent = event.dataTransfer.files[0].name;
            }
        });
        fileInput.addEventListener("change", () => {
            if (fileInput.files.length) dropzone.querySelector("strong").textContent = fileInput.files[0].name;
        });
    }
});
