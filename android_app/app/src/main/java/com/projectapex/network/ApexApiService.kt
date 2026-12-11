package com.projectapex.network

import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Query
import java.util.concurrent.TimeUnit

interface ApexApiService {
    @GET("api/v1/agent/status")
    suspend fun getStatus(): AgentStatusDto

    @POST("api/v1/agent/start")
    suspend fun startAgent(@Body request: AgentStartRequestDto): AgentStatusDto

    @POST("api/v1/agent/pause")
    suspend fun pauseAgent(): AgentStatusDto

    @POST("api/v1/agent/stop")
    suspend fun stopAgent(): AgentStatusDto

    @POST("api/v1/agent/emergency-stop")
    suspend fun emergencyStop(@Body request: EmergencyStopRequestDto): AgentStatusDto

    @GET("api/v1/decisions")
    suspend fun getDecisions(@Query("limit") limit: Int = 25): List<DecisionLogDto>

    @GET("api/v1/training/episodes")
    suspend fun getTrainingEpisodes(@Query("limit") limit: Int = 50): List<TrainingEpisodeDto>
}

object ApexNetworkClient {
    fun createService(baseUrl: String, apiToken: String): ApexApiService {
        val normalizedUrl = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"
        val client = OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(15, TimeUnit.SECONDS)
            .addInterceptor { chain ->
                val req = chain.request().newBuilder()
                    .addHeader("Authorization", "Bearer $apiToken")
                    .build()
                chain.proceed(req)
            }
            .build()

        return Retrofit.Builder()
            .baseUrl(normalizedUrl)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(ApexApiService::class.java)
    }

    fun connectTelemetryWebSocket(
        baseUrl: String,
        listener: WebSocketListener
    ): WebSocket {
        val wsUrl = baseUrl
            .replace("https://", "wss://")
            .replace("http://", "ws://")
            .trimEnd('/') + "/ws/telemetry"
        val client = OkHttpClient.Builder()
            .readTimeout(0, TimeUnit.MILLISECONDS)
            .build()
        val request = Request.Builder().url(wsUrl).build()
        return client.newWebSocket(request, listener)
    }
}
