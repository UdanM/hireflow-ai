
import plotly.express as px


COLORS = {
    "gemini": "#60A5FA",
    "deepseek": "#A78BFA",
    "hybrid": "#2DD4BF",
    "COMPLETED": "#2DD4BF",
    "FAILED": "#F87171",
    "PENDING": "#FBBF24",
    "UNKNOWN": "#94A3B8",
    "NOTIFY": "#2DD4BF",
    "KEEP": "#60A5FA",
    "MANUAL_REVIEW": "#FBBF24",
    "LABEL_REJECTION": "#A78BFA",
}


def style_chart(fig, height=350):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Arial",
            color="#CBD5E1",
            size=13,
        ),
        margin=dict(l=20, r=20, t=40, b=20),
        height=height,
        legend_title_text="",
        hoverlabel=dict(
            bgcolor="#151E2E",
            font_color="#F1F5F9",
        ),
    )

    return fig


def bar_chart(
    data,
    x,
    y,
    title=None,
    color=None,
    percentage=False,
):
    fig = px.bar(
        data,
        x=x,
        y=y,
        color=color,
        title=title,
        text_auto=True,
        color_discrete_map=COLORS,
        color_discrete_sequence=["#38BDF8"],
        barmode="group",
    )

    fig.update_traces(
        marker_line_width=0,
        textposition="outside",
        cliponaxis=False,
    )

    if percentage:
        fig.update_yaxes(
            range=[0, 115],
            ticksuffix="%",
        )

    return style_chart(fig)


def donut_chart(data, names, values, title=None):
    fig = px.pie(
        data,
        names=names,
        values=values,
        title=title,
        hole=0.65,
        color=names,
        color_discrete_map=COLORS,
    )

    fig.update_traces(
        textposition="inside",
        textinfo="percent",
    )

    return style_chart(fig)


def line_chart(data, x, y, title=None):
    fig = px.line(
        data,
        x=x,
        y=y,
        title=title,
        markers=True,
    )

    fig.update_traces(
        line=dict(color="#38BDF8", width=3),
        marker=dict(size=7),
    )

    return style_chart(fig)


def confusion_matrix_chart(matrix):
    fig = px.imshow(
        matrix,
        text_auto=True,
        aspect="auto",
        color_continuous_scale=[
            "#151E2E",
            "#164E63",
            "#22D3EE",
        ],
        labels={
            "x": "Predicted category",
            "y": "Actual category",
            "color": "Count",
        },
    )

    fig.update_xaxes(tickangle=-35)

    return style_chart(fig, height=500)
