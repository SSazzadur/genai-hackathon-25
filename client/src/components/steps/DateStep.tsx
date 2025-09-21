"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { format } from "date-fns";
import { Calendar as CalendarIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Label } from "@/components/ui/label";
import { TripFormData } from "@/types/trip";

interface DateStepProps {
	data: Partial<TripFormData>;
	onUpdate: (data: Partial<TripFormData>) => void;
	onNext: () => void;
}

export function DateStep({ data, onUpdate, onNext }: DateStepProps) {
	const [startDate, setStartDate] = useState<Date | undefined>(data.start_date ? new Date(data.start_date) : undefined);
	const [endDate, setEndDate] = useState<Date | undefined>(data.end_date ? new Date(data.end_date) : undefined);

	useEffect(() => {
		onUpdate({
			start_date: startDate ? format(startDate, "yyyy-MM-dd") : "",
			end_date: endDate ? format(endDate, "yyyy-MM-dd") : "",
		});
	}, [startDate, endDate, onUpdate]);

	const handleKeyPress = (e: React.KeyboardEvent) => {
		if (e.key === "Enter" && startDate && endDate) {
			onNext();
		}
	};

	return (
		<motion.div
			initial={{ opacity: 0, y: 20 }}
			animate={{ opacity: 1, y: 0 }}
			className="space-y-6"
			onKeyDown={handleKeyPress}
		>
			<div className="text-center mb-8">
				<motion.div
					initial={{ scale: 0 }}
					animate={{ scale: 1 }}
					transition={{ delay: 0.2, type: "spring", stiffness: 200 }}
					className="w-16 h-16 bg-gradient-to-br from-chart-1 to-chart-1/80 rounded-full flex items-center justify-center mx-auto mb-4"
				>
					<CalendarIcon className="w-8 h-8 text-white" />
				</motion.div>
								<p className="text-muted-foreground">
					When would you like to travel?
				</p>
			</div>

			<div className="grid grid-cols-1 md:grid-cols-2 gap-6">
				<div className="space-y-3">
					<Label className="text-base font-medium">Departure Date</Label>
					<Popover>
						<PopoverTrigger asChild>
							<Button
								variant="outline"
								className={cn(
									"w-full h-12 justify-start text-left font-normal border-2 focus:border-primary",
									!startDate && "text-muted-foreground"
								)}
							>
								<CalendarIcon className="mr-2 h-4 w-4" />
								{startDate ? format(startDate, "PPP") : "Pick start date"}
							</Button>
						</PopoverTrigger>
						<PopoverContent className="w-auto p-0">
							<Calendar
								mode="single"
								selected={startDate}
								onSelect={setStartDate}
								disabled={date => date < new Date()}
								initialFocus
							/>
						</PopoverContent>
					</Popover>
				</div>

				<div className="space-y-3">
					<Label className="text-base font-medium">Return Date</Label>
					<Popover>
						<PopoverTrigger asChild>
							<Button
								variant="outline"
								className={cn(
									"w-full h-12 justify-start text-left font-normal border-2 focus:border-primary",
									!endDate && "text-muted-foreground"
								)}
							>
								<CalendarIcon className="mr-2 h-4 w-4" />
								{endDate ? format(endDate, "PPP") : "Pick end date"}
							</Button>
						</PopoverTrigger>
						<PopoverContent className="w-auto p-0">
							<Calendar
								mode="single"
								selected={endDate}
								onSelect={setEndDate}
								disabled={date => date < (startDate || new Date())}
								initialFocus
							/>
						</PopoverContent>
					</Popover>
				</div>
			</div>

			{startDate && endDate && (
				<motion.div
					initial={{ opacity: 0, y: 10 }}
					animate={{ opacity: 1, y: 0 }}
					className="bg-gradient-to-r from-muted to-muted/50 p-4 rounded-lg text-center"
				>
					<p className="text-foreground">
						Trip duration: {Math.ceil((endDate.getTime() - startDate.getTime()) / (1000 * 60 * 60 * 24))} days
					</p>
				</motion.div>
			)}

			<div className="text-center text-sm text-muted-foreground">
				{!startDate || !endDate ? "Please select both departure and return dates" : "Press Enter to continue"}
			</div>
		</motion.div>
	);
}
