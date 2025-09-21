"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import { CheckCircle, Clock, Loader2 } from "lucide-react";
import { TripFormData, ProgressUpdate, TripPlanResult } from "@/types/trip";

interface ProgressTrackerProps {
	isVisible: boolean;
	onComplete: (result: TripPlanResult) => void;
	onError: (error: string) => void;
	formData: TripFormData | null;
}

const API_BASE_URL = "https://hackaton-ai-agent.onrender.com/plan";
const API_KEY = process.env.NEXT_PUBLIC_API_KEY!;

export function ProgressTracker({ isVisible, onComplete, onError, formData }: ProgressTrackerProps) {
	const [progress, setProgress] = useState(0);
	const [currentAgent, setCurrentAgent] = useState("Trip Planner");
	const [currentTask, setCurrentTask] = useState("Initializing your personalized trip planning...");
	const [completedTasks, setCompletedTasks] = useState<string[]>([]);
	const [totalTasks, setTotalTasks] = useState(5);
	const [isConnecting, setIsConnecting] = useState(true);
	const abortControllerRef = useRef<AbortController | null>(null);
	const fallbackProgressRef = useRef<NodeJS.Timeout | null>(null);

	const handleTripResult = useCallback(
		(result: TripPlanResult) => {
			// Clear fallback progress
			if (fallbackProgressRef.current) {
				clearInterval(fallbackProgressRef.current);
				fallbackProgressRef.current = null;
			}

			setProgress(100);
			setTimeout(() => {
				onComplete(result);
			}, 1000); // Small delay to show 100% completion
		},
		[onComplete]
	);

	const startTripPlanning = useCallback(async () => {
		if (!formData) return;

		setIsConnecting(true);
		setProgress(0);
		setCompletedTasks([]);

		try {
			// Create abort controller for this request
			abortControllerRef.current = new AbortController();

			const response = await fetch(API_BASE_URL, {
				method: "POST",
				headers: {
					"Content-Type": "application/json",
					"X-API-Key": API_KEY,
				},
				body: JSON.stringify(formData),
				signal: abortControllerRef.current.signal,
			});

			if (!response.ok) {
				throw new Error(`HTTP error! status: ${response.status}`);
			}

			setIsConnecting(false);

			// Start fallback progress in case we don't receive progress updates
			fallbackProgressRef.current = setInterval(() => {
				setProgress(prev => {
					const newProgress = Math.min(prev + 2, 90); // Slowly increment but never reach 100

					// Update current task based on progress
					if (newProgress < 20) {
						setCurrentTask("Analyzing your preferences and destinations...");
					} else if (newProgress < 40) {
						setCurrentTask("Finding the best activities and attractions...");
					} else if (newProgress < 60) {
						setCurrentTask("Optimizing your daily itinerary...");
					} else if (newProgress < 80) {
						setCurrentTask("Calculating costs and budget breakdown...");
					} else {
						setCurrentTask("Finalizing your personalized travel plan...");
					}

					return newProgress;
				});
			}, 1000);

			// Handle streaming response
			const reader = response.body?.getReader();
			const decoder = new TextDecoder();

			if (!reader) {
				throw new Error("No response body available");
			}

			let buffer = "";

			while (true) {
				const { done, value } = await reader.read();

				if (done) break;

				buffer += decoder.decode(value, { stream: true });

				// Process complete JSON objects
				const lines = buffer.split("\n");
				buffer = lines.pop() || ""; // Keep incomplete line in buffer

				for (const line of lines) {
					if (line.trim()) {
						// Handle Server-Sent Events format (data: prefix)
						let jsonStr = line;
						if (line.startsWith("data: ")) {
							jsonStr = line.substring(6); // Remove 'data: ' prefix
						}

						// Skip empty data or keep-alive messages
						if (!jsonStr || jsonStr.trim() === "") {
							continue;
						}

						try {
							const data = JSON.parse(jsonStr);

							if (data.type === "progress") {
								handleProgressUpdate(data as ProgressUpdate);
							} else if (data.type === "result") {
								// Clear fallback progress since we got the final result
								if (fallbackProgressRef.current) {
									clearInterval(fallbackProgressRef.current);
									fallbackProgressRef.current = null;
								}

								// Handle progress data from the result if available
								if (data.data.meta && data.data.meta.progress_summary) {
									const progressSummary = data.data.meta.progress_summary;
									setProgress(progressSummary.progress_percent);
									setCompletedTasks(progressSummary.completed_tasks);
									setTotalTasks(progressSummary.total_tasks);
									setCurrentTask("Trip planning completed successfully!");
								}

								// Extract the trip result from the nested structure
								const tripResult = {
									trip_planner_result: data.data.trip_planner_result,
								};
								handleTripResult(tripResult as TripPlanResult);
								return; // Complete
							}
						} catch (parseError) {
							console.warn("Failed to parse JSON line:", jsonStr, "Error:", parseError);
						}
					}
				}
			}
		} catch (error: unknown) {
			// Clear fallback progress on error
			if (fallbackProgressRef.current) {
				clearInterval(fallbackProgressRef.current);
				fallbackProgressRef.current = null;
			}

			if (error instanceof Error && error.name === "AbortError") {
				return;
			}
			const errorMessage = error instanceof Error ? error.message : "Unknown error occurred";
			onError(errorMessage || "Failed to plan trip. Please try again.");
		}
	}, [formData, onError, handleTripResult]);

	useEffect(() => {
		if (isVisible && formData) {
			startTripPlanning();
		}

		return () => {
			if (abortControllerRef.current) {
				abortControllerRef.current.abort();
			}
			if (fallbackProgressRef.current) {
				clearInterval(fallbackProgressRef.current);
			}
		};
	}, [isVisible, formData, startTripPlanning]);

	const handleProgressUpdate = (update: ProgressUpdate) => {
		// Clear fallback progress when we get real updates
		if (fallbackProgressRef.current) {
			clearInterval(fallbackProgressRef.current);
			fallbackProgressRef.current = null;
		}

		setProgress(update.data.progress_percent);
		setCurrentAgent(update.data.current_agent);
		setCurrentTask(update.data.current_task);
		setCompletedTasks(update.data.completed_tasks);
		setTotalTasks(update.data.total_tasks);
	};

	if (!isVisible) return null;

	return (
		<div className="min-h-screen bg-gradient-to-br from-background to-muted flex items-center justify-center p-4">
			<motion.div
				initial={{ opacity: 0, scale: 0.9 }}
				animate={{ opacity: 1, scale: 1 }}
				exit={{ opacity: 0, scale: 0.9 }}
				className="w-full max-w-2xl"
			>
				<Card className="shadow-2xl border-0 bg-card/80 backdrop-blur-lg">
					<CardHeader className="text-center space-y-4">
						<motion.div initial={{ scale: 0.9 }} animate={{ scale: 1 }} transition={{ duration: 0.5 }}>
							<CardTitle className="text-3xl font-bold bg-gradient-to-r from-primary to-primary/70 bg-clip-text text-transparent">
								Planning Your Perfect Trip
							</CardTitle>
						</motion.div>

						<div className="space-y-2">
							<div className="flex justify-between items-center text-sm text-muted-foreground">
								<span>AI Planning Progress</span>
								<span>{Math.round(progress)}% Complete</span>
							</div>
							<Progress value={progress} className="h-3" />
						</div>
					</CardHeader>

					<CardContent className="space-y-6">
						{isConnecting ? (
							<motion.div
								initial={{ opacity: 0, y: 20 }}
								animate={{ opacity: 1, y: 0 }}
								className="text-center space-y-4"
							>
								<Loader2 className="w-12 h-12 mx-auto animate-spin text-primary" />
								<div>
									<h3 className="text-xl font-semibold text-foreground">Connecting to AI Agent</h3>
									<p className="text-muted-foreground">Initializing your personalized trip planner...</p>
								</div>
							</motion.div>
						) : (
							<div className="space-y-6">
								{/* Current Agent Status */}
								<motion.div
									initial={{ opacity: 0, x: -20 }}
									animate={{ opacity: 1, x: 0 }}
									className="bg-muted/50 p-4 rounded-lg"
								>
									<div className="flex items-center gap-3 mb-2">
										<Clock className="w-5 h-5 text-primary" />
										<h4 className="font-semibold text-foreground">Current Agent: {currentAgent}</h4>
									</div>
									<p className="text-sm text-muted-foreground">{currentTask}</p>
								</motion.div>

								{/* Completed Tasks */}
								<div className="space-y-3">
									<h4 className="font-medium text-foreground">Completed Tasks</h4>
									<div className="grid gap-2">
										<AnimatePresence>
											{completedTasks.map((task, index) => (
												<motion.div
													key={task}
													initial={{ opacity: 0, x: -20 }}
													animate={{ opacity: 1, x: 0 }}
													transition={{ delay: index * 0.1 }}
													className="flex items-center gap-2"
												>
													<CheckCircle className="w-4 h-4 text-green-500" />
													<Badge variant="outline" className="text-xs">
														{task}
													</Badge>
												</motion.div>
											))}
										</AnimatePresence>
									</div>
								</div>

								{/* Progress Indicator */}
								<motion.div
									initial={{ opacity: 0, y: 20 }}
									animate={{ opacity: 1, y: 0 }}
									className="text-center space-y-2"
								>
									<div className="text-sm text-muted-foreground">
										Processing {completedTasks.length} of {totalTasks} planning stages
									</div>
									<div className="flex justify-center">
										<Loader2 className="w-6 h-6 animate-spin text-primary" />
									</div>
								</motion.div>
							</div>
						)}
					</CardContent>
				</Card>
			</motion.div>
		</div>
	);
}
