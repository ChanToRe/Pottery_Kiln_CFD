# Figures Fig 1–10 of the article assembled one by one (PLOS: width ≤ 7.5 in, height ≤ 8.75 in, 600 dpi, Times)
#   env/kiln/bin/Rscript Rscripts/assemble_figures.R      (called by Rscripts/make_figures.sh graphs)
#   -> Results/figures/assembled/FigN.tif (LZW), FigN.jpeg (quality 95)
# - panels taken as written in Results/figures/ by make_figures.sh
# - R cannot read TIFF: panels drawn in R (section, enlarged fireboxes, segment line graphs) rerun with the
#   original scripts, only the save function changed, to get PNG (cache/)
# - axes only on the outer panels (left column wider by the vertical axis, bottom row taller by the horizontal axis);
#   panels joined at their own size
# - colour bar: same ParaView Jet as the panels (rom/colormaps.py _JET), 0–1,200 ℃, horizontal below the figure
# - layout: column titles, horizontal rules, row titles
suppressMessages({library(grid); library(png); library(here)})

FONT <- "Times New Roman"
R <- here("Results/figures")
OUT <- file.path(R, "assembled"); CACHE <- file.path(OUT, "cache")
dir.create(CACHE, showWarnings = FALSE, recursive = TRUE)
PT <- 9                                    # title text [pt]
W <- 7.5                                   # figure width [in]

# ── PNG versions of the R panels ─────────────────────────────
local({
    e <- new.env()
    e$tiff <- function(filename, ..., compression = NULL) png(file.path(CACHE, sub("\\.tiff$", ".png", basename(filename))), ...)
    e$jpeg <- function(filename, ..., quality = NULL) png(tempfile(fileext = ".png"), ...)   # JPEG discarded
    sys.source(here("Rscripts/Fig_Section.R"), envir = e)
    e2 <- new.env()
    e2$ggsave <- function(filename, plot, ..., compression = NULL, quality = NULL) {
        if (grepl("\\.tiff$", filename))
            ggplot2::ggsave(file.path(CACHE, sub("\\.tiff$", ".png", basename(filename))), plot, ...)
    }
    sys.source(here("Rscripts/Fig_Segments.R"), envir = e2)
})
rd <- function(...) readPNG(file.path(...))

# ── drawing tools ───────────────────────────────────────────
txt <- function(label, x, y, just = "centre", size = PT, ...)
    grid.text(label, x = unit(x, "in"), y = unit(y, "in"), just = just,
              gp = gpar(fontfamily = FONT, fontsize = size, lineheight = 1.0, ...))
img <- function(a, x, y, w, h)              # (x, y) = top left [in]
    grid.draw(rasterGrob(a, x = unit(x, "in"), y = unit(y, "in"), width = unit(w, "in"), height = unit(h, "in"),
                         just = c("left", "top"), interpolate = TRUE))
hline <- function(x0, x1, y) grid.lines(unit(c(x0, x1), "in"), unit(c(y, y), "in"), gp = gpar(lwd = 0.6, col = "grey40"))

JET <- list(c(0, 0, 0, 0.5625), c(0.111111, 0, 0, 1), c(0.36508, 0, 1, 1), c(0.492063, 0.5, 1, 0.5),
            c(0.619047, 1, 1, 0), c(0.873016, 1, 0, 0), c(1, 0.5, 0, 0))
jet <- function(f) {
    s <- do.call(rbind, JET)
    rgb(approx(s[, 1], s[, 2], f)$y, approx(s[, 1], s[, 3], f)$y, approx(s[, 1], s[, 4], f)$y)
}
colorbar <- function(xc, y, w = 3.6, h = 0.13) {   # y = top of the bar [in]
    x0 <- xc - w / 2
    grid.draw(rasterGrob(matrix(jet(seq(0, 1, length.out = 600)), nrow = 1), x = unit(x0, "in"), y = unit(y, "in"),
                         width = unit(w, "in"), height = unit(h, "in"), just = c("left", "top"), interpolate = TRUE))
    grid.rect(unit(x0, "in"), unit(y, "in"), unit(w, "in"), unit(h, "in"), just = c("left", "top"),
              gp = gpar(fill = NA, lwd = 0.5))
    for (v in seq(0, 1200, 200)) {
        xv <- x0 + w * v / 1200
        grid.lines(unit(c(xv, xv), "in"), unit(c(y - h, y - h - 0.04), "in"), gp = gpar(lwd = 0.5))
        txt(format(v, big.mark = ","), xv, y - h - 0.10, size = 8)
    }
    txt("Temperature (°C)", x0 - 0.12, y - h / 2, just = "right", size = 8)
}

out <- function(name, h, fun) {
    tiff(file.path(OUT, paste0(name, ".tif")), width = W, height = h, units = "in", res = 600,
         compression = "lzw", type = "cairo", family = FONT); fun(h); invisible(dev.off())
    jpeg(file.path(OUT, paste0(name, ".jpeg")), width = W, height = h, units = "in", res = 600,
         quality = 95, type = "cairo", family = FONT); fun(h); invisible(dev.off())
    cat(sprintf("%-6s %.2f × %.2f in\n", name, W, h))
}

# panel grid: cols × rows name matrix; column widths and row heights from the real pixel sizes of the first row and column
grid_panels <- function(dir, files, s, x0, ytop) {   # s = px/in
    a <- lapply(files, function(f) rd(dir, f)); dim(a) <- dim(files)
    cw <- sapply(seq_len(ncol(files)), function(j) dim(a[[1, j]])[2])
    rh <- sapply(seq_len(nrow(files)), function(i) dim(a[[i, 1]])[1])
    xs <- x0 + c(0, cumsum(cw))[seq_along(cw)] / s
    ys <- ytop - c(0, cumsum(rh))[seq_along(rh)] / s
    for (i in seq_along(rh)) for (j in seq_along(cw)) {
        p <- a[[i, j]]; img(p, xs[j], ys[i], dim(p)[2] / s, dim(p)[1] / s)
    }
    list(xs = xs, ys = ys, cw = cw / s, rh = rh / s, w = sum(cw) / s, h = sum(rh) / s,
         ax = (cw[1] - cw[min(2, length(cw))]) / s, top = rh[1] / s)  # ax = width of the vertical axis of the left column
}

# temperature field figures (Fig 3, 6, 8): column titles, horizontal rule, row titles, panels, colour bar [, line graph below]
field_fig <- function(name, dir, cols, rows, heads, rlab, s, below = NULL, below_h = 0) {
    files <- outer(rows, cols, function(r, c) paste0(c, "_", r, ".png"))
    probe <- rd(dir, files[1, 1]); probe2 <- rd(dir, files[nrow(files), 1])
    cw <- sapply(cols, function(c) dim(rd(dir, paste0(c, "_", rows[1], ".png")))[2])
    gw <- sum(cw) / s; gh <- (dim(probe)[1] * (length(rows) - 1) + dim(probe2)[1]) / s
    lab <- 0.55; head <- 0.42; cb <- 0.55
    H <- head + gh + cb + below_h
    out(name, H, function(H) {
        x0 <- lab + (W - lab - gw) / 2
        g <- grid_panels(dir, files, s, x0, H - head)
        for (j in seq_along(cols)) {
            xc <- g$xs[j] + (if (j == 1) g$ax else 0) + (g$cw[j] - (if (j == 1) g$ax else 0)) / 2
            txt(heads[j], xc, H - 0.04, just = c("centre", "top"))
        }
        hline(x0 + g$ax * 0.6, x0 + g$w, H - head + 0.03)
        for (i in seq_along(rows)) txt(rlab[i], x0 - 0.05, g$ys[i] - g$top / 2, just = "right")
        colorbar(x0 + g$ax + (g$w - g$ax) / 2 + 0.45, H - head - gh - 0.12)
        if (!is.null(below)) {
            b <- rd(CACHE, below); bw <- W; bh <- bw * dim(b)[1] / dim(b)[2]
            img(b, 0, below_h, bw, bh)
        }
    })
}

# 3D geometry figures (Fig 2, 4, 7): one row, column titles
row_fig <- function(name, dir, files, heads, head = 0.42) {
    a <- lapply(files, function(f) rd(dir, f))
    tw <- sum(sapply(a, function(p) dim(p)[2])); s <- tw / W
    h <- max(sapply(a, function(p) dim(p)[1])) / s
    out(name, head + h, function(H) {
        x <- 0
        for (k in seq_along(a)) {
            p <- a[[k]]; w <- dim(p)[2] / s
            img(p, x, H - head, w, dim(p)[1] / s)
            txt(heads[k], x + w / 2, H - 0.04, just = c("centre", "top"))
            x <- x + w
        }
        hline(0.15, W - 0.15, H - head + 0.03)
    })
}

FORMS <- c("A\nHorizontal firebox, unstepped", "B\nHorizontal firebox, stepped", "C\nVertical firebox, stepped")
TH <- sprintf("%.1f h", c(53.2, 59.4, 65.6, 71.8, 78.0))

# Fig 1 longitudinal section + fireboxes A, B, C
local({
    m <- rd(CACHE, "Fig_Section.png"); fb <- lapply(c("A", "B", "C"), function(f) rd(CACHE, paste0("Firebox_", f, ".png")))
    mh <- W * dim(m)[1] / dim(m)[2]; fw <- W / 3; fh <- fw * dim(fb[[1]])[1] / dim(fb[[1]])[2]; head <- 0.40
    out("Fig1", mh + head + fh, function(H) {
        img(m, 0, H, W, mh)
        for (k in 1:3) {
            img(fb[[k]], (k - 1) * fw, fh, fw, fh)
            txt(FORMS[k], (k - 0.5) * fw, fh + head - 0.02, just = c("centre", "top"))
        }
    })
})
row_fig("Fig2", file.path(R, "fig1_forms_3d"), c("form_A_3d.png", "form_B_3d.png", "form_C_3d.png"), FORMS)
field_fig("Fig3", file.path(R, "fig2_cfd_panels"), c("A", "B", "C"), paste0("t", 1:5), FORMS,
          sprintf("t = %d s", c(9, 17, 26, 34, 43)), s = 431)
row_fig("Fig4", file.path(R, "fig3_length_3d"), sprintf("length_L%03d.png", c(25, 45, 65, 85)),
        c("2.5 m", "4.5 m", "6.5 m", "8.5 m"))
file.copy(file.path(R, "kiln_length/Kiln_Length.tiff"), file.path(OUT, "Fig5.tif"), overwrite = TRUE)
file.copy(file.path(R, "kiln_length/Kiln_Length.jpeg"), file.path(OUT, "Fig5.jpeg"), overwrite = TRUE)
field_fig("Fig6", file.path(R, "fig4_length_panels"), c("L25", "L45", "L65", "L85"), paste0("t", 1:5),
          c("2.5 m", "4.5 m", "6.5 m", "8.5 m"), TH, s = 594, below = "Fig_Segments_Length.png", below_h = 3.0)
row_fig("Fig7", file.path(R, "fig5_steps_3d"), sprintf("steps_S%02d.png", c(0, 6, 12, 20)),
        c("No steps", "6 steps", "12 steps", "20 steps"))
field_fig("Fig8", file.path(R, "fig6_steps_panels"), c("S00", "S06", "S12", "S20"), paste0("t", 1:5),
          c("No steps", "6 steps", "12 steps", "20 steps"), TH, s = 498, below = "Fig_Segments_Steps.png", below_h = 3.0)
for (k in c(9, 10)) {
    src <- c("9" = "Fig_Form", "10" = "Fig_Length")[as.character(k)]
    file.copy(file.path(R, "graphs", paste0(src, ".tiff")), file.path(OUT, sprintf("Fig%d.tif", k)), overwrite = TRUE)
    file.copy(file.path(R, "graphs", paste0(src, ".jpeg")), file.path(OUT, sprintf("Fig%d.jpeg", k)), overwrite = TRUE)
}
cat("→", OUT, "\n")
