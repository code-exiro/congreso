// Estilos compartidos de contraste para controles MUI ubicados sobre tarjetas oscuras (glass).

export const darkFieldSx = {
  "& .MuiInputBase-root": { color: "#ffffff" },
  "& .MuiInputBase-input": {
    color: "#ffffff",
    "&::placeholder": { color: "rgba(255, 255, 255, 0.68)", opacity: 1 },
    "&.Mui-disabled": {
      color: "rgba(255, 255, 255, 0.6)",
      WebkitTextFillColor: "rgba(255, 255, 255, 0.6)",
    },
  },
  "& .MuiSelect-select": { color: "#ffffff" },
  "& .MuiInputLabel-root": { color: "rgba(255, 255, 255, 0.8)" },
  "& .MuiInputLabel-root.Mui-focused": { color: "#e7c77d" },
  "& .MuiInputLabel-root.Mui-disabled": { color: "rgba(255, 255, 255, 0.55)" },
  "& .MuiOutlinedInput-notchedOutline": { borderColor: "rgba(255, 255, 255, 0.32)" },
  "& .MuiOutlinedInput-root:hover .MuiOutlinedInput-notchedOutline": {
    borderColor: "rgba(255, 255, 255, 0.65)",
  },
  "& .MuiOutlinedInput-root.Mui-focused .MuiOutlinedInput-notchedOutline": {
    borderColor: "#e7c77d",
  },
  "& .MuiOutlinedInput-root.Mui-disabled .MuiOutlinedInput-notchedOutline": {
    borderColor: "rgba(255, 255, 255, 0.18)",
  },
  "& .MuiSvgIcon-root, & .MuiSelect-icon": { color: "#ffffff" },
  "& .MuiFormHelperText-root": { color: "rgba(255, 255, 255, 0.72)" },
  "& input::-webkit-calendar-picker-indicator": { filter: "invert(1)" },
};

export const darkDisabledGoldSx = {
  "&.Mui-disabled": {
    bgcolor: "rgba(231, 199, 125, 0.24)",
    color: "rgba(255, 255, 255, 0.78)",
    border: "1px solid rgba(231, 199, 125, 0.25)",
  },
};

export const solidDisabledGoldSx = {
  "&.Mui-disabled": {
    bgcolor: "#8e866f",
    color: "#ffffff",
  },
};

export const darkDisabledOutlineSx = {
  "&.Mui-disabled": {
    borderColor: "rgba(255, 255, 255, 0.22)",
    color: "rgba(255, 255, 255, 0.55)",
  },
};

export const darkCheckboxSx = {
  color: "rgba(255, 255, 255, 0.85)",
  "&.Mui-checked": { color: "#e7c77d" },
  "&.Mui-disabled": { color: "rgba(255, 255, 255, 0.35)" },
};

export const darkNeutralChipSx = {
  bgcolor: "rgba(255, 255, 255, 0.14)",
  color: "#ffffff",
  fontWeight: 700,
};
