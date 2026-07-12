import { createSlice, createAsyncThunk } from "@reduxjs/toolkit";
import api from "../api/client";

export const fetchHcps = createAsyncThunk("hcps/fetch", async () => {
  const { data } = await api.get("/hcps");
  return data;
});

const hcpsSlice = createSlice({
  name: "hcps",
  initialState: {
    list: [],
    selectedHcpId: null,
    status: "idle",
  },
  reducers: {
    selectHcp(state, action) {
      state.selectedHcpId = action.payload;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchHcps.pending, (state) => {
        state.status = "loading";
      })
      .addCase(fetchHcps.fulfilled, (state, action) => {
        state.status = "succeeded";
        state.list = action.payload;
        if (!state.selectedHcpId && action.payload.length) {
          state.selectedHcpId = action.payload[0].id;
        }
      })
      .addCase(fetchHcps.rejected, (state) => {
        state.status = "failed";
      });
  },
});

export const { selectHcp } = hcpsSlice.actions;
export default hcpsSlice.reducer;
